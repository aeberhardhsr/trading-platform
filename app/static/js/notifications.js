"use strict";
const notifications = (() => {
    const key = "alpina.toast";

    function show(text, type = "success") {
        // A manual popover stays visible above modal dialogs without moving focus.
        document.querySelector(".toast")?.remove();
        const toast = document.createElement("div");
        toast.className = "toast";
        toast.setAttribute("role", type === "error" ? "alert" : "status");
        toast.dataset.type = type;
        toast.popover = "manual";
        const icon = document.createElement("span");
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = type === "error" ? "!" : "✓";
        toast.append(icon, document.createTextNode(text));
        (Array.from(document.querySelectorAll("dialog:modal")).at(-1) || document.body).append(toast);
        toast.showPopover();
        setTimeout(() => {
            toast.classList.add("fading");
            setTimeout(() => toast.remove(), 200);
        }, 2000);
    }

    function success(path, data, method) {
        const labels = {
            "auth/add-user": "Benutzer hinzugefügt.",
            "auth/change-device": "Authenticator gewechselt.",
            "auth/disable": "Benutzer gesperrt.",
            "settings/mode": "Betriebsmodus gewechselt.",
            "settings/connections": data.remove ? "Verbindung entfernt." : "Verbindung gespeichert.",
            "safety/pause": "Not-Aus ausgelöst.",
            "safety/resume": "Wiederanlauf bestätigt.",
            "safety/reduce": "Auftrag zur Prüfung übermittelt.",
            "paper-sessions": "Paper-Sitzung erstellt.",
            "demo": "Demo geladen.",
            "policy": "Risikoeinstellungen gespeichert."
        };
        if (Object.hasOwn(labels, path)) return labels[path];
        if (data.action === "archive" || data.state === "ARCHIVED") return "Eintrag archiviert.";
        if (method === "PATCH") return "Änderungen gespeichert.";
        if (method === "DELETE" || data.remove) return "Eintrag entfernt.";
        if (path.endsWith("/test")) return "Test beauftragt.";
        if (path.endsWith("/cancel")) return "Stornierung angefordert.";
        if (data.action === "clone") return "Kopie erstellt.";
        if (["bots", "models", "risk-groups", "sources", "strategies", "hypotheses"].includes(path)) return "Eintrag erstellt.";
        return "Aktion bestätigt.";
    }

    function reload(text) {
        // Persist only our own confirmation text, never form contents or server responses.
        try {
            sessionStorage.setItem(key, text);
        } catch {
            show(text);
        }
        location.reload();
    }
    try {
        const pending = sessionStorage.getItem(key);
        sessionStorage.removeItem(key);
        if (pending && document.body.dataset.csrf) show(pending);
    } catch {}
    return {
        show,
        success,
        reload
    };
})();