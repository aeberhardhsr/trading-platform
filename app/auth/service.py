import hmac
import json
import secrets
from datetime import timedelta

import pyotp
import segno
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import local_setup, secure_cookie
from app.core.db import (
    Problem,
    StepUpRequired,
    account,
    digest,
    engine,
    event,
    now,
    one,
    require,
    secret,
    sql,
)

ph = PasswordHasher()


def require_fresh(user):
    if now() - user["mfa_at"] > timedelta(minutes=5):
        raise StepUpRequired()


def crypt():
    return Fernet(secret("fernet").encode())


def factor(name, scope):
    require(1 <= len(name) <= 60, "Benutzername erforderlich")
    seed = pyotp.random_base32()
    uri = pyotp.TOTP(seed).provisioning_uri(name=name, issuer_name="Alpina")
    token = crypt().encrypt(json.dumps([name, scope, seed]).encode())
    return dict(key=seed, qr=segno.make_qr(uri).png_data_uri(scale=5), challenge=token.decode())


def current(request, c):
    sid = digest(request.cookies.get("session", ""))
    u = one(
        c,
        "select s.*,u.role from sessions s join users u using(name) where token=:t and expires>now() and enabled",
        t=sid,
    )
    require(u, "Bitte anmelden", 401)
    if request.method != "GET":
        require(hmac.compare_digest(request.headers.get("X-CSRF", ""), u["csrf"]), "CSRF-Nachweis fehlt", 403)
    return u


def verified_factor(data, name, scope):
    try:
        owner, bound, seed = json.loads(crypt().decrypt(str(data.get("challenge", "")).encode(), ttl=300))
    except (InvalidToken, ValueError):
        raise Problem("QR-Code erneut anfordern", 403) from None
    require(owner == name and bound == scope, "QR-Code erneut anfordern", 403)
    instant = now()
    otp = pyotp.TOTP(seed)
    require(otp.verify(data["otp"], for_time=instant), "MFA ungültig", 403)
    return seed, otp.timecode(instant)


def verify_password(user, password):
    try:
        ph.verify(user["password"], password)
    except VerificationError:
        raise Problem("Anmeldung fehlgeschlagen", 401) from None


def consume_code(c, user, code):
    otp = pyotp.TOTP(crypt().decrypt(user["mfa"].encode()).decode())
    instant = now()
    step = otp.timecode(instant)
    require(step > user["last_step"] and otp.verify(code, for_time=instant), "Neuen MFA-Code verwenden", 401)
    sql(c, "update users set last_step=:s where name=:n", s=step, n=user["name"])


def change_device(c, a, u, op, data):
    # Never accept a target name from the client. Bind enrolment to this session and device.
    user = one(c, "select * from users where name=:n and enabled for update", n=u["name"])
    require(user, "Bitte anmelden", 401)
    scope = digest(["device", u["token"], user["mfa"]])
    if op == "device-factor":
        verify_password(user, data["password"])
        consume_code(c, user, data["otp"])
        return factor(user["name"], scope)
    seed, step = verified_factor(data, user["name"], scope)
    recovery = secrets.token_urlsafe(24)
    sql(
        c,
        "update users set mfa=:m, recovery=:r, last_step=:s where name=:n",
        m=crypt().encrypt(seed.encode()).decode(),
        r=digest(recovery),
        s=step,
        n=user["name"],
    )
    sql(c, "delete from sessions where name=:n", n=user["name"])
    event(c, a, "user.mfa_changed", {}, actor=user["name"])
    return dict(recovery=recovery)


def enroll(c, data, role, scope):
    name = data["name"].strip()
    require(
        1 <= len(name) <= 60 and len(data["password"]) >= 14 and role in ("owner", "operator", "reader"),
        "Name, Rolle und mindestens 14 Passwortzeichen erforderlich",
    )
    seed, step = verified_factor(data, name, scope)
    recovery = secrets.token_urlsafe(24)
    sql(
        c,
        "insert into users(name,role,password,mfa,recovery,last_step) values(:n,:r,:p,:m,:v,:step)",
        step=step,
        n=name,
        r=role,
        p=ph.hash(data["password"]),
        m=crypt().encrypt(seed.encode()).decode(),
        v=digest(recovery),
    )
    event(c, account(c), "user.created", dict(name=name, role=role), actor=name)
    return recovery


def auth(request, response, op, data):
    ip = request.client.host
    require(request.headers.get("X-Requested-With") == "desk", "Anfrage abgelehnt", 403)
    with engine().begin() as c:
        sql(c, "delete from failures where created<now()-interval '10 minutes'")
        require(
            sql(c, "select count(*) from failures where ip=:ip", ip=ip).scalar() < 12,
            "Zu viele Versuche",
            429,
        )
        sql(c, "insert into failures(ip) values(:ip)", ip=ip)
    with engine().begin() as c:
        result = {}
        a = account(c)
        if op in ("setup", "factor"):
            require(
                local_setup(request) and not one(c, "select 1 from users"),
                "Einrichtung gesperrt",
                403,
            )
            if op == "factor":
                return factor(data["name"].strip(), "setup")
            result["recovery"] = enroll(c, data, "owner", "setup")
            from app.modules.operations.release import defaults

            if not a["policy"]:
                defaults(c, a)
        elif op in ("device-factor", "change-device"):
            u = current(request, c)
            result = change_device(c, a, u, op, data)
            if op == "device-factor":
                return result
            data["name"] = u["name"]
        elif op in ("logout", "reauth", "add-user", "user-factor", "disable"):
            u = current(request, c)
            if op == "logout":
                sql(c, "delete from sessions where token=:t", t=u["token"])
                response.delete_cookie("session")
                return {}
            if op != "reauth":
                require(u["role"] == "owner", "Eigentümer erforderlich", 403)
                require_fresh(u)
                if op == "disable":
                    require(data["name"] != u["name"], "Eigene Sperre unzulässig")
                    sql(c, "update users set enabled=false where name=:n", n=data["name"])
                    sql(c, "delete from sessions where name=:n", n=data["name"])
                    event(c, a, "user.disabled", {"name": data["name"]}, actor=u["name"])
                    return {}
                require(
                    not one(c, "select name from users where name=:n", n=data["name"].strip()),
                    "Benutzer vorhanden",
                    409,
                )
                # A step-up rotates the cookie but keeps the original session expiry.
                invite_scope = digest(["invite", u["name"], u["expires"]])
                if op == "user-factor":
                    return factor(data["name"].strip(), invite_scope)
                return {"recovery": enroll(c, data, data["role"], invite_scope)}
            data["name"] = u["name"]
        else:
            require(op in ("login", "recover"), "Unbekannte Aktion", 404)
        user = one(c, "select * from users where name=:n and enabled for update", n=data["name"].strip())
        require(user, "Anmeldung fehlgeschlagen", 401)
        if op == "recover":
            require(
                user["recovery"]
                and hmac.compare_digest(user["recovery"], digest(data["recovery"]))
                and len(data["password"]) >= 14,
                "Wiederherstellung gesperrt",
                403,
            )
            seed = pyotp.random_base32()
            sql(
                c,
                "update users set recovery=null,password=:p,mfa=:m,last_step=0 where name=:n",
                p=ph.hash(data["password"]),
                m=crypt().encrypt(seed.encode()).decode(),
                n=user["name"],
            )
            sql(c, "delete from sessions where name=:n", n=user["name"])
            event(c, a, "user.recovered", {}, actor=user["name"])
            return {"key": seed}
        if op not in ("reauth", "change-device"):
            verify_password(user, data["password"])
        if op not in ("setup", "change-device"):
            consume_code(c, user, data["otp"])
        token = secrets.token_urlsafe(40)
        csrf = secrets.token_hex(24)
        sql(
            c,
            "delete from sessions where token=:t or expires<now()",
            t=digest(request.cookies.get("session", "")),
        )
        sql(
            c,
            "insert into sessions(token,name,csrf) values(:t,:n,:x)",
            t=digest(token),
            n=user["name"],
            x=csrf,
        )
        sql(c, "delete from failures where ip=:ip", ip=ip)
        if op in ("reauth", "change-device"):
            sql(c, "update sessions set expires=:e where token=:t", e=u["expires"], t=digest(token))
        event(c, a, "session.created", {}, actor=user["name"])
        response.set_cookie(
            "session", token, httponly=True, secure=secure_cookie(request), samesite="strict", max_age=28800
        )
        return dict(**result, csrf=csrf)
