"use strict";
const notifications = (() => {
    const key = "alpina.toast";

    let previous = "";
    let previousAt = 0;

    function toastRoot() {
        const host = Array.from(document.querySelectorAll("dialog:modal")).at(-1) || document.body;
        let root = document.getElementById("toast-root");
        if (!root) {
            root = document.createElement("div");
            root.id = "toast-root";
            root.className = "toast-root";
            root.setAttribute("role", "region");
            root.setAttribute("aria-live", "polite");
            root.setAttribute("aria-atomic", "false");
            root.setAttribute("aria-label", "Benachrichtigungen");
            root.popover = "manual";
        }
        // Keep the close button usable inside native modal dialogs.
        if (root.parentElement !== host) host.append(root);
        if (!root.matches(":popover-open")) root.showPopover();
        return root;
    }

    function show(text, type = "success", heading = "Erfolgreich gespeichert") {
        const error = type === "error";
        const id = type + "::" + text;
        const now = Date.now();
        if (id === previous && now - previousAt < 1200) return;
        previous = id;
        previousAt = now;

        const root = toastRoot();
        const toast = document.createElement("div");
        toast.className = error ? "toast toast-error" : "toast toast-success";
        toast.setAttribute("role", error ? "alert" : "status");

        const icon = document.createElement("span");
        icon.className = "toast-icon";
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = error ? "!" : "✓";

        const content = document.createElement("div");
        content.className = "toast-content";
        const title = document.createElement("div");
        title.className = "toast-title";
        title.textContent = error ? "Fehler" : heading;
        const message = document.createElement("div");
        message.className = "toast-message";
        message.textContent = text;
        content.append(title, message);

        const close = document.createElement("button");
        close.className = "toast-close";
        close.type = "button";
        close.setAttribute("aria-label", "Benachrichtigung schliessen");
        close.textContent = "×";
        toast.append(icon, content, close);
        root.append(toast);

        function dismiss() {
            if (toast.classList.contains("toast-hide")) return;
            clearTimeout(timer);
            toast.classList.add("toast-hide");
            setTimeout(() => {
                toast.remove();
                if (!root.childElementCount) root.remove();
            }, 300);
        }
        const timer = setTimeout(dismiss, 2000);
        close.addEventListener("click", dismiss);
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
            "paper-cloud/grant": "Projektion für OpenAI freigegeben.",
            "paper-cloud/revoke": "OpenAI-Freigabe widerrufen.",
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