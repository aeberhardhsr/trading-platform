"use strict";
const lists = (() => {
    const localState = new Map();
    let controller, timer;

    function populate(grid, page) {
        const form = grid.querySelector("form");
        const rows = Array.from(grid.querySelectorAll("tbody tr"));
        const cell = row => row.cells[Number(grid.dataset.column)].textContent.trim();
        const filter = form.elements.namedItem("status");
        const saved = localState.get(grid.dataset.column);
        if (!grid.dataset.initialized) {
            grid.dataset.initialized = "true";
            for (const key of new Set(rows.map(cell))) filter.add(new Option(key, key));
            if (saved)
                for (const [name, value] of saved.data) form.elements.namedItem(name).value = value;
        }
        const data = new FormData(form);
        const q = data.get("q").trim().toLowerCase();
        const filtered = rows.filter(row => (!filter.value || cell(row) === filter.value) && row.textContent.toLowerCase().includes(q));
        if (!grid.rows) grid.rows = rows;
        const matches = new Set(filtered);
        const ordered = grid.rows.filter(r => matches.has(r));
        if (data.get("sort") === "asc") ordered.reverse();
        const size = Number(data.get("size"));
        const total = ordered.length,
            pages = Math.max(1, Math.ceil(total / size));
        page = Math.max(1, Math.min(page ?? saved?.page ?? 1, pages));
        localState.set(grid.dataset.column, {
            data,
            page
        });
        rows.forEach(row => row.hidden = true);
        const first = (page - 1) * size;
        for (const row of ordered.slice(first, first + size)) {
            row.hidden = false;
            grid.querySelector("tbody").append(row);
        }
        const bar = grid.querySelector(".pager");
        const count = document.createElement("span");
        count.setAttribute("aria-live", "polite");
        count.textContent = (total ? first + 1 : 0) + "–" + Math.min(first + size, total) + " von " + total;
        bar.replaceChildren(count);
        if (pages === 1) return;

        function button(n, title, label, disabled = false) {
            const el = document.createElement("button");
            el.dataset.pageNo = n;
            el.type = "button";
            el.textContent = title;
            el.setAttribute("aria-label", label);
            if (n === page) el.setAttribute("aria-current", "page");
            el.disabled = disabled;
            bar.append(el);
        }
        button(page - 1, "‹", "Zurück", page === 1);
        for (let i = 1; i <= pages; i++) {
            if (i === 1 || i === pages || Math.abs(page - i) <= 1) button(i, i, "Seite " + i);
            else if (Math.abs(page - i) === 2) bar.append("…");
        }
        button(page + 1, "›", "Weiter", page === pages);
    }

    function decorateAction(button) {
        const d = button.dataset;
        const action = d.body ? JSON.parse(d.body).action : "";
        const mode = d.open || d.path?.split("/").pop() || "";
        const icon = "detailsValue" in d ? "information-circle" : d.history ? "clock" :
            d.id && mode === "create" ? "pencil" : mode.startsWith("copy") ? "square-3-stack-3d" :
            mode.startsWith("rollback") ? "arrow-uturn-left" :
            ({
                device: "shield-check",
                create: "square-3-stack-3d",
                disable: "x-mark",
                test: "arrow-path",
                start: "arrow-right",
                pause: "clock",
                exit_only: "arrow-left",
                archive: "cube",
                cancel: "x-mark",
                ack: "check",
                decision: "check",
                judge: "pencil"
            })[action || mode] || "magnifying-glass";
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.classList.add("list-icon");
        svg.setAttribute("aria-hidden", "true");
        svg.setAttribute("viewBox", "0 0 24 24");
        const use = document.createElementNS(svg.namespaceURI, "use");
        use.setAttribute("href", "/static/vendor/heroicons-outline-2.2.0.svg#" + icon);
        svg.append(use);
        const label = document.createElement("span");
        label.textContent = button.textContent.trim();
        button.replaceChildren(svg, label);
        button.classList.add("action-menu-item");
        if (["disable", "archive", "cancel"].includes(action || mode)) button.classList.add("destructive");
    }

    function init() {
        // Use the visible column names as labels when rows stack on narrow screens.
        document.querySelectorAll("table[data-stack]:not(.stack-ready)").forEach(table => {
            const headers = table.tHead.rows[0].cells;
            for (const row of table.tBodies[0].rows) {
                // Subsequent discrepancies share the first row's timestamp.
                let column = row.hasAttribute("data-continuation") ? 1 : 0;
                for (const cell of row.cells) {
                    if (cell.colSpan < headers.length) cell.dataset.label = headers[column].textContent;
                    column += cell.colSpan;
                }
            }
            table.classList.add("stack-ready");
        });
        document.querySelectorAll('[data-grid="local"]').forEach(grid => populate(grid));
        document.querySelectorAll(".row-menu dialog").forEach(dialog => dialog.closest("td").append(dialog));
        document.querySelectorAll("[data-action-menu] > button:not(.action-menu-item)").forEach(decorateAction);
    }
    async function update(form, page) {
        const grid = form.closest("[data-grid]");
        if (!grid.isConnected) return;
        if (grid.dataset.grid === "local") return populate(grid, page);
        const url = new URL(location.href);
        url.search = "";
        for (const [name, value] of new FormData(form))
            if (value) url.searchParams.set(name, value);
        url.searchParams.set("page", page);
        const request = controller = new AbortController();
        grid.setAttribute("aria-busy", "true");
        try {
            const response = await fetch(url, {
                signal: request.signal,
                headers: {
                    "X-List-Only": "1"
                }
            });
            if (response.redirected) return location.assign("/login");
            if (!response.ok) throw new Error("Liste konnte nicht geladen werden");
            const fresh = new DOMParser().parseFromString(await response.text(), "text/html").querySelector("[data-grid=remote]");
            if (request.signal.aborted || !grid.isConnected) return;
            if (!fresh || fresh.dataset.context !== grid.dataset.context) return location.reload();
            const focus = form.contains(document.activeElement) ? document.activeElement : null;
            const position = focus?.selectionStart;
            history.replaceState(null, "", url);
            grid.replaceWith(fresh);
            init();
            if (focus) {
                const replacement = fresh.querySelector("form").elements.namedItem(focus.name);
                replacement.focus({
                    preventScroll: true
                });
                if (position != null) replacement.setSelectionRange(position, position);
            }
        } catch (e) {
            if (e.name !== "AbortError") message(e.message);
        } finally {
            grid.removeAttribute("aria-busy");
        }
    }

    function schedule(form, page = 1, delay = 0) {
        clearTimeout(timer);
        controller?.abort();
        timer = setTimeout(() => update(form, page), delay);
    }
    document.addEventListener("input", e => {
        if (e.target.matches(".list-toolbar input[type=search]")) schedule(e.target.form, 1, 250);
    });
    document.addEventListener("change", e => {
        if (e.target.matches(".list-toolbar select")) schedule(e.target.form);
    });
    document.addEventListener("submit", e => {
        if (!e.target.matches(".list-toolbar")) return;
        e.preventDefault();
        schedule(e.target);
    });
    document.addEventListener("click", e => {
        const action = e.target.closest("[data-page-no]");
        if (!action) return;
        const form = action.closest("[data-grid]").querySelector(".list-toolbar");
        schedule(form, Number(action.dataset.pageNo || 1));
    });
    init();
    return {
        init
    };
})();
