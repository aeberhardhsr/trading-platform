"use strict";
// Checks run in the service that holds the key. Only a version reference is sent.
document.addEventListener("click", async e => {
    const button = e.target.closest("[data-check]");
    if (!button || button.disabled) return;
    const card = button.closest(".integration");
    const status = card.querySelector("[data-check-result]");
    const show = (state, text) => {
        status.hidden = false;
        status.dataset.state = state;
        status.textContent = text;
    };
    button.disabled = true;
    card.setAttribute("aria-busy", "true");
    show("pending", "Verbindung wird geprüft …");
    try {
        const {
            id
        } = await send("settings/connections/test", {
            name: button.dataset.check,
            version: Number(button.dataset.version)
        });
        for (let i = 0; i < 40 && card.isConnected; i++) {
            await new Promise(resolve => setTimeout(resolve, 800));
            const response = await fetch("/api/v1/jobs/" + id, {
                signal: AbortSignal.timeout(5000)
            });
            if (!response.ok) throw new Error("Testergebnis nicht verfügbar. Sitzung und Modus prüfen.");
            const job = await response.json();
            if (job.status === "DONE" && job.result?.message) {
                show(job.result.ok ? "ok" : "error", job.result.message);
                return;
            }
            if (!["PENDING", "WORKING"].includes(job.status)) break;
        }
        show("error", "Kein Ergebnis erhalten. Dienst und Netzwerk prüfen.");
    } catch (error) {
        if (error.name === "AbortError") status.hidden = true;
        else show("error", error.message);
    } finally {
        button.disabled = false;
        card.removeAttribute("aria-busy");
    }
});
// Preview the same API path used by the gateway. Never include credentials.
function previewOllama(dialog) {
    const fields = dialog.querySelector("form").elements;
    const host = fields.host.value.trim();
    const port = fields.port.value;
    const scheme = fields.scheme.value;
    const path = fields.api_path.value.replace(/\/+$/, "");
    const address = host.includes(":") ? "[" + host + "]" : host;
    dialog.querySelector("[data-ollama-url]").textContent =
        host && port ? scheme + "://" + address + ":" + port + path + "/tags" : "Host und Port angeben";
}
document.addEventListener("input", e => {
    const dialog = e.target.closest("#connect-ollama");
    if (dialog && e.target.name !== "token") previewOllama(dialog);
});
document.addEventListener("click", e => {
    if (e.target.closest('[data-open="connect-ollama"]')) {
        previewOllama(document.getElementById("connect-ollama"));
    }
});
