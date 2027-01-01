"use strict";
(() => {
    const sidebar = document.getElementById("app-sidebar");
    const toggle = sidebar.querySelector(".sidebar-toggle");
    const brand = sidebar.querySelector(".sidebar-brand");
    const desktop = matchMedia("(min-width: 1024px)");
    const root = document.documentElement;
    const storageKey = "alpina.sidebar.collapsed";

    function setCollapsed(collapsed) {
        root.dataset.sidebarCollapsed = String(collapsed);
        toggle.setAttribute("aria-expanded", String(!collapsed));
        toggle.title = collapsed ? "Seitenleiste ausklappen" : "Seitenleiste einklappen";
        toggle.setAttribute("aria-label", toggle.title);
        brand.inert = collapsed;
    }

    function restore() {
        let collapsed = false;
        try {
            collapsed = localStorage.getItem(storageKey) === "true";
        } catch {}
        setCollapsed(desktop.matches && collapsed);
        sidebar.classList.remove("show");
    }
    restore();
    desktop.addEventListener("change", restore);
    toggle.addEventListener("click", () => {
        sidebar.classList.add("sidebar-animated");
        const collapsed = root.dataset.sidebarCollapsed !== "true";
        setCollapsed(collapsed);
        try {
            localStorage.setItem(storageKey, String(collapsed));
        } catch {}
    });

    function closeUserMenu(focus = false) {
        const button = document.querySelector("[data-user-menu-button]");
        document.querySelector("[data-user-menu]").classList.add("hidden");
        button.setAttribute("aria-expanded", "false");
        if (focus) button.focus();
    }
    document.addEventListener("click", e => {
        const button = e.target.closest("[data-user-menu-button]");
        if (button) {
            const menu = button.closest("[data-user-menu-wrapper]").querySelector("[data-user-menu]");
            document.querySelector(".popover:popover-open")?.hidePopover();
            button.setAttribute("aria-expanded", String(!menu.classList.toggle("hidden")));
        } else if (!e.target.closest("[data-user-menu]") || e.target.closest("a,button")) {
            closeUserMenu();
        }
        if (!e.target.closest("#app-sidebar,#menu")) sidebar.classList.remove("show");
    });
    document.addEventListener("keydown", e => {
        if (e.key === "Escape" && document.querySelector("[data-user-menu]:not(.hidden)")) closeUserMenu(true);
    });
})();