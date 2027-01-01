"use strict";
const $ = s => document.querySelector(s);
const ctx = document.body.dataset;

function showDetails(value, text = "Details geladen.") {
    const modal = $("#details");
    const labels = {
        ...JSON.parse(modal.querySelector("[data-details]").dataset.labels),
        body: "Konfiguration",
        id: "ID",
        created: "Erstellt",
        updated: "Aktualisiert",
        kind: "Art",
        aid: "Konto",
        actor: "Benutzer",
        result: "Ergebnis"
    };

    function render(obj) {
        if (obj === null || typeof obj !== "object") return document.createTextNode(obj == null ? "–" : String(obj));
        const dl = document.createElement("dl");
        for (const [key, v] of Object.entries(obj)) {
            const term = document.createElement("dt"),
                entry = document.createElement("dd");
            term.textContent = Array.isArray(obj) ? "Nr. " + (Number(key) + 1) :
                Object.hasOwn(labels, key) ? labels[key] : key.replaceAll("_", " ");
            entry.append(render(v));
            dl.append(term, entry);
        }
        return dl;
    }
    modal.querySelector("[data-details]").replaceChildren(render(value));
    modal.showModal();
    notifications.show(text, "success", "Erfolgreich geladen");
}

function applyTheme(mode) {
    document.documentElement.dataset.theme = mode;
    document.querySelectorAll("[data-theme-choice]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.themeChoice === mode)));
}
if (ctx.csrf) {
    applyTheme(document.documentElement.dataset.theme);
    // Native popovers keep the menu outside scrolling table boundaries.
    document.addEventListener("beforetoggle", e => {
        if (!e.target.matches(".popover")) return;
        const box = e.target;
        const trigger = document.querySelector('[popovertarget="' + box.id + '"]');
        const opening = e.newState === "open";
        trigger?.setAttribute("aria-expanded", String(opening));
        if (!trigger || !opening) return;
        positionMenu(box, trigger);
    }, true);

    function positionMenu(box, trigger) {
        const rect = trigger.getBoundingClientRect();
        const width = box.offsetWidth || Math.min(192, innerWidth - 16);
        box.style.right = Math.max(8, Math.min(innerWidth - rect.right, innerWidth - width - 8)) + "px";
        const above = rect.bottom > innerHeight * 0.55;
        box.style.top = above ? "auto" : rect.bottom + 6 + "px";
        box.style.bottom = above ? innerHeight - rect.top + 6 + "px" : "auto";
        box.style.maxHeight = Math.max(80, (above ? rect.top : innerHeight - rect.bottom) - 16) + "px";
    }

    function followMenu() {
        const box = $(".row-menu:popover-open");
        if (!box) return;
        const trigger = box.previousElementSibling;
        const rect = trigger.getBoundingClientRect();
        const bounds = trigger.closest(".scroll").getBoundingClientRect();
        if (rect.bottom < 0 || rect.top > innerHeight || rect.right < bounds.left || rect.left > bounds.right) {
            box.hidePopover();
        } else positionMenu(box, trigger);
    }
    document.addEventListener("toggle", e => {
        if (e.target.matches(".row-menu:popover-open")) followMenu();
    }, true);
    window.addEventListener("resize", followMenu);
    document.addEventListener("scroll", followMenu, true);
    document.addEventListener("keydown", e => {
        if (e.key === "Escape" && !document.querySelector("dialog[open],.popover:popover-open")) $("aside").classList.remove("show");
    });
}

function clearFactor() {
    if (!$("#factor")) return;
    $("#enrollment").hidden = true;
    $("#qr").removeAttribute("src");
    $("#key").textContent = "";
    $("#challenge").value = "";
    $("#factor").textContent = "QR-Code anzeigen";
}
document.addEventListener("input", e => {
    if (e.target.name === "name" && e.target.form?.querySelector("#factor")) clearFactor();
});
document.addEventListener("close", e => {
    if (e.target.querySelector?.("form[data-path='settings/connections']")) e.target.querySelector("form").reset();
    if (e.target.id === "account") {
        clearFactor();
        e.target.querySelector("form").reset();
    }
}, true);

function sales(form) {
    return [...form.querySelectorAll("[data-sale]")].map(row => ({
        bot: row.dataset.sale,
        quantity: row.querySelector("[name=qty]").value.trim(),
        price: row.querySelector("[name=floor]").value.trim()
    })).filter(x => x.quantity || x.price)
}

function showSales(form, res) {
    form.querySelector("pre").textContent = res.rows.map(row => row.symbol + " · " + row.status + "\nBestand " + row.held + " · Maximaler Verkauf " + row.quantity + " · Rest bei Vollausführung " + row.remaining + "\n" + (row.reason || "Preisgrenze " + row.price + " USDT · Gebühr am Limit " + row.fee + " USDT") + (row.job ? "\nAuftrag " + row.job : "")).join("\n\n");
}
document.addEventListener("input", e => {
    const f = e.target.form;
    if (f?.dataset.path === "safety/reduce" && e.target.name !== "confirm") {
        delete f.dataset.preview;
        f.querySelector("pre").textContent = ""
    }
});

function resetProjection(form) {
    const area = form.querySelector("[data-cloud-preview]");
    if (!area) return;
    delete form.projection;
    delete form.previewRequest;
    area.querySelector("pre").textContent = "";
    area.querySelector("output").textContent = "";
    area.querySelector("fieldset").disabled = true;
    for (const box of area.querySelectorAll("input[type=checkbox]")) box.checked = false;
    form.elements.rights_ref.value = "";
    form.querySelector(".primary").disabled = true;
}
document.addEventListener("change", e => {
    if (e.target.matches("[data-cloud-preview] select")) resetProjection(e.target.form);
});
document.addEventListener("click", async e => {
    const b = e.target.closest("[data-projection]");
    if (!b) return;
    const f = b.form;
    resetProjection(f);
    const area = b.closest("[data-cloud-preview]");
    const profile = f.elements.profile.value;
    const nonce = f.previewRequest = Symbol();
    try {
        const response = await fetch("/api/v1/paper-cloud/" + area.dataset.cloudPreview +
            "?profile=" + encodeURIComponent(profile), {cache: "no-store"});
        const preview = await response.json();
        if (nonce !== f.previewRequest || !f.closest("dialog").open) return;
        if (!response.ok) throw new Error(preview.message || "Vorschau gesperrt");
        const s = preview.scope;
        if (s.account !== ctx.account || s.profile !== profile) throw new Error("Ansicht neu laden");
        const state = preview.state === "CLOUD_GRANTED" ? "Freigegeben" : "Gesperrt";
        area.querySelector("output").textContent = state + " · " + s.task + " · " + s.model + " · " + s.key +
            " v" + s.input_version + " · Profil v" + s.profile_version;
        area.querySelector("pre").textContent = preview.messages.map(m => m.role + "\n" + m.content).join("\n\n");
        f.projection = {profile, kind: s.kind, key: s.key, task: s.task, provider: s.provider,
            fingerprint: s.fingerprint, version: preview.version};
        area.querySelector("fieldset").disabled = false;
        f.querySelector(".primary").disabled = false;
    } catch (err) {
        if (nonce === f.previewRequest) message(err.message);
    }
});

function fields(form) {
    if (form.dataset.path === "paper-cloud/grant") {
        const data = Object.fromEntries(new FormData(form));
        if (!form.projection || data.profile !== form.projection.profile) throw new Error("Vorschau erneut prüfen");
        return {...data, ...form.projection};
    }
    if (form.dataset.path === "safety/reduce") {
        if (!form.dataset.preview) throw new Error("Zuerst Auswirkungen prüfen");
        return {
            items: sales(form),
            preview: form.dataset.preview,
            confirm: form.elements.namedItem("confirm").value
        }
    }
    if (form.dataset.path === "settings/pilot-approve") {
        if (!form.approval) throw new Error("Zuerst Auswirkung prüfen");
        return form.approval;
    }
    if (form.querySelector("[data-editor]") || ["judge", "proposal"].includes(form.closest("dialog")?.id)) {
        const obj = editor.read(form);
        if (form.dataset.version) obj.version = Number(form.dataset.version);
        return obj;
    }
    const data = Object.fromEntries(new FormData(form));
    if (data.version) data.version = Number(data.version);
    return data
}
let stream;
async function send(path, data, method = "POST", key = crypto.randomUUID(), retried = false) {
    const rotates = ["auth/reauth", "auth/change-device"].includes(path);
    if (rotates) stream?.close();
    try {
        return await request();
    } finally {
        if (rotates) connectStream();
    }

    async function request() {
        const r = await fetch("/api/v1/" + path, {
            method,
            headers: {
                "Content-Type": "application/json",
                "X-CSRF": ctx.csrf || "",
                "X-Generation": ctx.generation || "",
                "X-Paper-Release": ctx.paperRelease || "",
                "X-Mode": ctx.mode || "",
                "X-Account": ctx.account || "",
                "Idempotency-Key": key,
                "X-Requested-With": "desk"
            },
            body: JSON.stringify(data)
        });
        const answer = await r.json();
        if (r.status === 403 && answer.code === "MFA_REQUIRED" && ctx.csrf && !retried && !rotates) {
            if (!await security.stepUp()) throw new DOMException("Aktion abgebrochen.", "AbortError");
            return send(path, data, method, key, true);
        }
        if (!r.ok) throw new Error([answer.message, ...(answer.fields || [])].join(" · "));
        if (rotates) ctx.csrf = answer.csrf;
        return answer;
    }
}

function message(str, type = "error") {
    const el = $("dialog[open] [role=alert]") || $(".login #message");
    if (el) {
        el.hidden = false;
        el.textContent = str;
    }
    if (ctx.csrf) notifications.show(str, type, "Hinweis");
}
async function execute(path, data, method, el) {
    el.disabled = true;
    try {
        if (["auth/setup", "auth/add-user"].includes(path) && !data.challenge) throw new Error("Zuerst QR-Code anzeigen und scannen");
        const res = await send(path, data, method);
        const success = notifications.success(path, data, method);
        if (path === "auth/device-factor") {
            if (el.closest("dialog").open) security.deviceStage(el.form, res);
        } else if (path === "safety/reduce") {
            const f = el.form;
            delete f.dataset.preview;
            showSales(f, res);
            message("Ausführungen und offene Restmengen unter Aufträge kontrollieren.", "success");
        } else if (res.recovery) {
            clearFactor();
            if (path === "auth/change-device") security.deviceStage(el.form);
            else el.form?.reset();
            $("dialog[open]")?.close();
            if (ctx.csrf) {
                security.recovery(res.recovery);
                notifications.show(success);
            } else if ($("#continue")) {
                message("Wiederherstellungscode sicher aufbewahren – " + res.recovery);
                $("#login").hidden = true;
                $("#continue").hidden = false
            }
        } else if (path === "auth/logout") location.assign("/login");
        else if (path.startsWith("auth/") && $("#login")) location.assign("/dashboard");
        else notifications.reload(success);
    } catch (e) {
        if (e.name !== "AbortError") message(e.message)
    } finally {
        el.disabled = false
    }
}
document.addEventListener("submit", e => {
    const form = e.target;
    if (form.hasAttribute("data-display")) {
        e.preventDefault();
        const dlg = form.closest("dialog");
        dlg.close();
        dlg.confirmAction?.();
        delete dlg.confirmAction;
        return;
    }
    if (!form.dataset.path && !form.dataset.op) return;
    e.preventDefault();
    try {
        execute(form.dataset.path || "auth/" + form.dataset.op, fields(form), form.dataset.method, form.querySelector(".primary"))
    } catch (err) {
        if (err.name !== "AbortError") message(err.message)
    }
});
document.addEventListener("click", async e => {
    const b = e.target.closest("button");
    if (!b) return;
    const d = b.dataset;
    if (d.themeChoice) {
        applyTheme(d.themeChoice);
        try {
            localStorage.setItem("alpina.theme", d.themeChoice);
        } catch {}
        return;
    }
    if (d.detailsValue || d.history || d.open || d.path) b.closest(":popover-open")?.hidePopover();
    if ("rowDetails" in d) return b.closest("tr").querySelector("[data-details-value]").click();
    if (d.detailsValue) return showDetails(JSON.parse(d.detailsValue));
    if (d.history) {
        try {
            const response = await fetch(d.history);
            if (response.redirected) return location.assign("/login");
            if (!response.ok) throw new Error();
            const doc = new DOMParser().parseFromString(await response.text(), "text/html");
            if (doc.body.dataset.account !== ctx.account || doc.body.dataset.generation !== ctx.generation) return location.reload();
            const history = JSON.parse(doc.querySelector("[data-history-content]").dataset.detailsValue);
            const comparison = doc.querySelector("[data-comparison]");
            return showDetails(comparison ? {
                Vergleich: JSON.parse(comparison.dataset.detailsValue),
                Verlauf: history
            } : history, "Verlauf geladen.");
        } catch {
            message("Verlauf konnte nicht geladen werden");
            return
        }
    }
    if (d.open) {
        const dlg = document.getElementById(d.open);
        if (d.open === "account") clearFactor();
        editor.prepare(dlg, d);
        resetProjection(dlg.querySelector("form"));
        if (d.open === "device") security.deviceStage(dlg.querySelector("form"));
        dlg.showModal();
        dlg.querySelector(".modal-content").scrollTop = 0;
        dlg.querySelector(".modal-content :is(input:not([type=hidden]),select,textarea):enabled")?.focus({
            preventScroll: true
        });
        return;
    }
    if ("close" in d) b.closest("dialog").close();
    if (b.id === "menu" || b.id === "hide") $("aside").classList.toggle("show");
    try {
        if ("reduce" in d) {
            const f = b.form,
                items = sales(f);
            if (!items.length || items.some(r => !r.quantity || !r.price)) throw new Error("Menge und Mindestpreis je ausgewählter Position angeben");
            const res = await send("safety/reduce-preview", {
                items
            });
            f.dataset.preview = res.preview;
            showSales(f, res);
            message("Zwei Minuten gültig. Bestätigung beauftragt eine erneute Risikoprüfung.", "success");
        }
        if (b.id === "factor") {
            const name = fields(b.form).name.trim();
            if (!name) throw new Error("Zuerst Benutzername eingeben");
            b.disabled = true;
            try {
                const res = await send(ctx.csrf ? "auth/user-factor" : "auth/factor", {
                    name
                });
                if (name !== fields(b.form).name.trim()) return;
                b.form.elements.namedItem("otp").value = "";
                $("#message").hidden = true;
                $("#key").textContent = res.key;
                $("#qr").src = res.qr;
                $("#challenge").value = res.challenge;
                $("#enrollment").hidden = false;
                b.textContent = "Neuen QR-Code erzeugen";
            } finally {
                b.disabled = false
            }
        }
        if ("pilot" in d) {
            const f = b.form;
            if (!f.reportValidity()) return;
            const input = editor.read(f);
            const res = await send("settings/pilot-preview", input);
            if (JSON.stringify(input) !== JSON.stringify(editor.read(f))) throw new Error("Eingaben geändert. Vorschau erneut prüfen");
            f.querySelector("output").textContent = res.mode + " · " + res.bot + " · " + res.symbol + " · Limit " + res.limit + " USDT · " + res.impact;
            f.approval = {
                id: res.id,
                digest: res.digest,
                mode: res.mode
            };
            f.querySelector(".primary").disabled = false;
        }
        if ("preview" in d) {
            const res = await send("policy", {
                ...fields(b.form),
                preview: true
            });
            b.form.querySelector("output").textContent = "Neu verfügbar " + res.available + " USDT · Gebunden " + res.reserved + " USDT"
        }
        if (!d.path) return;
        const data = JSON.parse(d.body);
        if (d.path === "safety/pause" || d.path === "auth/logout") return execute(d.path, data, "POST", b);
        const modal = $("#confirm");
        modal.querySelector("[data-question]").textContent = d.path === "settings/mode" ? "Auf " + data.mode + " wechseln? Offene Aufträge bleiben bestehen. Neue Einstiege der bisherigen Umgebung werden gestoppt." : b.textContent.trim() + "?";
        modal.querySelector("[data-impact]").textContent = b.parentElement.querySelector(".evaluation")?.textContent || (data.remove ? "Gespeicherten Zugang für " + data.provider + " entfernen?" : data.name || b.closest("tr")?.cells[0].textContent.trim() || "");
        modal.confirmAction = () => execute(d.path, data, "POST", b);
        modal.showModal()
    } catch (err) {
        if (err.name !== "AbortError") message(err.message)
    }
});
if (ctx.csrf) connectStream();

let refresh;

function connectStream() {
    let version;
    stream = new EventSource("/api/v1/stream");
    const source = stream;
    source.addEventListener("session-ended", () => {
        source.close();
        if (source === stream) location.reload();
    });
    source.onerror = async () => {
        if (source !== stream) return;
        $("#connection").hidden = false;
        if (source.readyState === EventSource.CLOSED) {
            try {
                const res = await fetch("/api/v1/settings");
                if (source !== stream) return;
                if (res.status === 401) return location.replace("/login");
            } catch {}
            setTimeout(() => {
                if (stream === source) connectStream();
            }, 3000);
        }
    };
    stream.onmessage = e => {
        const v = JSON.parse(e.data);
        if (v.generation != ctx.generation || v.account !== ctx.account) {
            location.reload();
            return
        }
        const gap = !$("#connection").hidden;
        $("#connection").hidden = true;
        if (gap || version && version !== e.data) {
            clearTimeout(refresh);
            const busy = () => $("dialog[open],main details[open],[data-user-menu]:not(.hidden),.popover:popover-open,input:focus,textarea:focus,select:focus,[aria-busy=true]");
            refresh = setTimeout(async function update() {
                if (source !== stream) return;
                if (busy()) {
                    refresh = setTimeout(update, 600);
                    return
                }
                try {
                    const r = await fetch(location.href);
                    if (r.redirected) {
                        location.assign("/login");
                        return
                    }
                    if (r.ok) {
                        const doc = new DOMParser().parseFromString(await r.text(), "text/html");
                        if (busy()) {
                            refresh = setTimeout(update, 600);
                            return
                        }
                        if (source === stream && version === e.data) {
                            for (const old of document.querySelectorAll("[data-check-result]:not([hidden])")) {
                                const {
                                    check,
                                    version: saved
                                } = old.closest(".integration").querySelector("[data-check]").dataset;
                                const updated = doc.querySelector('[data-check="' + CSS.escape(check) + '"]');
                                if (updated?.dataset.version === saved) {
                                    updated.closest(".integration").querySelector("[data-check-result]").replaceWith(old.cloneNode(true));
                                }
                            }
                            for (const tag of ["main", "header"]) $(tag).replaceWith(doc.querySelector(tag));
                            lists.init();
                            applyTheme(document.documentElement.dataset.theme);
                        }
                    }
                } catch {
                    $("#connection").hidden = false
                }
            }, 300)
        }
        version = e.data
    };
}