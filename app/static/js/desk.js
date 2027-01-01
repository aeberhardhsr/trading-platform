"use strict";
const $ = s => document.querySelector(s);
const ctx = document.body.dataset;
const examples = {
    sources: {
        name: "Meldungen",
        category: "Krypto",
        url: "https://example.org/rss",
        type: "RSS",
        license: "META"
    },
    models: {
        name: "Analyse",
        provider: "Ollama",
        model: "",
        task: "Klassifikation"
    },
    strategies: {
        name: "Variante",
        strategy: "trend",
        params: {
            fast: 5,
            window: 20
        },
        rollback: "v1"
    },
    research: {
        name: "Versuch",
        assumption: "",
        success: "",
        abort: "",
        baseline: "Halten",
        dataset: "",
        bot: "",
        variants: [{
            fast: 5,
            window: 20
        }],
        periods: [],
        final_test: false,
        execution: {
            latency_bars: 1,
            slippage: "0",
            cancel_after: 1
        },
        max_runs: 1,
        capital: "10000",
        seconds: 30,
        max_cost: 0,
        scheduled: new Date().toISOString()
    },
    "risk-groups": {
        name: "Gruppe",
        weight: 0,
        limit: 0,
        positions: 1,
        asset: 100,
        risk: 5,
        loss: 10,
        drawdown: 0.05,
        turnover: 100,
        cooldown: 60,
        symbols: ["BTCUSDT"],
        strategies: ["trend"]
    }
};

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

function fields(form) {
    if (form.dataset.path === "safety/reduce") {
        if (!form.dataset.preview) throw new Error("Zuerst Auswirkungen prüfen");
        return {
            items: sales(form),
            preview: form.dataset.preview,
            confirm: form.elements.namedItem("confirm").value
        }
    }
    const data = Object.fromEntries(new FormData(form));
    if (data.json) {
        Object.assign(data, JSON.parse(data.json));
        delete data.json
    }
    if (data.version) data.version = Number(data.version);
    return data
}
async function send(path, data, method = "POST", key = crypto.randomUUID()) {
    const r = await fetch("/api/v1/" + path, {
        method,
        headers: {
            "Content-Type": "application/json",
            "X-CSRF": ctx.csrf || "",
            "X-Generation": ctx.generation || "",
            "X-Mode": ctx.mode || "",
            "X-Account": ctx.account || "",
            "Idempotency-Key": key,
            "X-Requested-With": "desk"
        },
        body: JSON.stringify(data)
    });
    const answer = await r.json();
    if (!r.ok) throw new Error([answer.message, ...(answer.fields || [])].join(" · "));
    return answer
}

function message(str) {
    const el = $("dialog[open] [role=alert]") || $("#message");
    el.hidden = false;
    el.textContent = str
}
async function execute(path, data, method, el) {
    el.disabled = true;
    try {
        if (["auth/setup", "auth/add-user"].includes(path) && !data.challenge) throw new Error("Zuerst QR-Code anzeigen und scannen");
        const res = await send(path, data, method);
        if (path === "safety/reduce") {
            const f = el.form;
            delete f.dataset.preview;
            showSales(f, res);
            message("Ausführungen und offene Restmengen unter Aufträge kontrollieren.");
        } else if (res.recovery) {
            clearFactor();
            el.form?.reset();
            $("dialog[open]")?.close();
            message("Wiederherstellungscode sicher aufbewahren – " + res.recovery);
            if ($("#continue")) {
                $("#login").hidden = true;
                $("#continue").hidden = false
            }
        } else if (path === "auth/logout") location.assign("/login");
        else if (path.startsWith("auth/") && $("#login")) location.assign("/dashboard");
        else location.reload()
    } catch (e) {
        message(e.message)
    } finally {
        el.disabled = false
    }
}
document.addEventListener("submit", e => {
    const form = e.target;
    if (!form.dataset.path && !form.dataset.op) return;
    e.preventDefault();
    try {
        execute(form.dataset.path || "auth/" + form.dataset.op, fields(form), form.dataset.method, form.querySelector(".primary"))
    } catch (err) {
        message(err.message)
    }
});
document.addEventListener("click", async e => {
    const b = e.target.closest("button");
    if (!b) return;
    const d = b.dataset;
    if (d.open) {
        const dlg = document.getElementById(d.open);
        if (d.open === "create" && dlg.querySelector("textarea")) dlg.querySelector("textarea").value = JSON.stringify(examples[ctx.page], null, 2);
        dlg.showModal()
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
            message("Zwei Minuten gültig. Bestätigung beauftragt eine erneute Risikoprüfung.");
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
            const f = b.form,
                res = await send("settings/pilot-preview", fields(f));
            f.querySelector("pre").textContent = JSON.stringify(res, null, 2);
            f.querySelector("textarea").value = JSON.stringify({
                id: res.id,
                digest: res.digest,
                mode: res.mode
            })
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
        modal.querySelector("p").textContent = d.path === "settings/mode" ? "Auf " + data.mode + " wechseln? Offene Aufträge bleiben bestehen. Neue Einstiege der bisherigen Umgebung werden gestoppt." : b.textContent;
        modal.querySelector("pre").textContent = b.parentElement.querySelector(".evaluation")?.textContent || (Object.keys(data).length ? JSON.stringify(data, null, 2) : "");
        $("#yes").onclick = () => {
            modal.close();
            execute(d.path, data, "POST", b)
        };
        modal.showModal()
    } catch (err) {
        message(err.message)
    }
});
if (ctx.csrf) {
    let version, refresh;
    const stream = new EventSource("/api/v1/stream");
    stream.onerror = () => $("#connection").hidden = false;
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
            const busy = () => $("dialog[open],details[open],input:focus,textarea:focus,select:focus");
            refresh = setTimeout(async function update() {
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
                        if (version === e.data) {
                            for (const tag of ["main", "header"]) $(tag).replaceWith(doc.querySelector(tag))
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