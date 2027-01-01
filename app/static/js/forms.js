"use strict";
// Config fields mirror the nested request models. Only declared fields are submitted.
const editor = (() => {
    const get = (obj, key) => key.split(".").reduce((v, k) => v?.[k], obj);

    function set(obj, key, value) {
        const parts = key.split(".");
        const leaf = parts.pop();
        for (const part of parts) obj = obj[part] ??= {};
        obj[leaf] = value;
    }

    function append(group, value = {}) {
        const item = group.querySelector("template").content.firstElementChild.cloneNode(true);
        group.querySelector("[data-add]").before(item);
        fill(item, value);
    }

    function fill(root, values) {
        for (const group of root.querySelectorAll("[data-collection]")) {
            group.querySelectorAll(".collection-item").forEach(row => row.remove());
            const data = get(values, group.dataset.collection);
            if (group.dataset.kind === "mapping") {
                Object.entries(data || {}).forEach(([key, value]) => append(group, {
                    key,
                    value
                }));
            } else if (group.dataset.kind === "periods") {
                (data || []).forEach(([from, to]) => append(group, {
                    from,
                    to
                }));
            } else(data || [{}]).forEach(value => append(group, value));
        }
        for (const field of root.querySelectorAll("[name]")) {
            if (field.closest(".collection-item") && !root.matches(".collection-item")) continue;
            const value = get(values, field.name);
            if (value == null) continue;
            if (field.type === "checkbox") field.checked = value;
            else if (field.multiple)
                for (const o of field.options) o.selected = value.includes(o.value);
            else if (field.type === "datetime-local") field.value = new Date(value).toISOString().slice(0, 16);
            else if (field.hasAttribute("data-list")) field.value = value.join("\n");
            else field.value = value;
        }
    }

    function read(root) {
        const result = {};
        for (const field of root.querySelectorAll("[name]:enabled")) {
            if (field.closest(".collection-item") && !root.matches(".collection-item")) continue;
            const text = field.value.trim();
            let value = text;
            if (field.type === "checkbox") value = field.checked;
            else if (field.multiple) value = Array.from(field.selectedOptions, x => x.value);
            else if (field.hasAttribute("data-list")) value = text.split(/[,\n]/).map(x => x.trim()).filter(Boolean);
            else if (field.type === "datetime-local" && text) value = new Date(text + "Z").toISOString();
            else if (field.type === "number" && !text) value = null;
            else if (field.name === "version") value = Number(text);
            else if (!text && field.name === "predecessor") value = null;
            set(result, field.name, value);
        }
        for (const group of root.querySelectorAll("[data-collection]")) {
            const rows = Array.from(group.querySelectorAll(".collection-item"), read);
            let value = rows;
            if (group.dataset.kind === "mapping") {
                value = Object.fromEntries(rows.map(r => [r.key, r.value]));
                if (Object.keys(value).length !== rows.length) throw new Error("Doppelte Zuordnung");
            } else if (group.dataset.kind === "periods") value = rows.map(r => [r.from, r.to]);
            else if (!rows.length) throw new Error("Mindestens eine Variante hinzufügen");
            set(result, group.dataset.collection, value);
        }
        return result;
    }

    function pilot(form) {
        const area = form.querySelector("[data-pilot-form]");
        const mode = form.elements.namedItem("mode").value;
        const target = JSON.parse(area.dataset.accounts)[mode];
        for (const field of ["account", "fingerprint"]) {
            const input = form.elements.namedItem(field);
            input.value = target[field];
            input.readOnly = Boolean(target[field]);
        }
        for (const block of area.querySelectorAll("[data-live]")) {
            block.hidden = mode !== "LIVE";
            for (const el of block.querySelectorAll("input,select,textarea")) {
                el.disabled = block.hidden;
                el.required = !block.hidden;
            }
        }
    }

    function invalidate(form) {
        if (!form?.querySelector("[data-pilot-form]")) return;
        delete form.approval;
        form.querySelector("output").textContent = "";
        form.querySelector(".primary").disabled = true;
    }

    function prepare(dialog, data) {
        const form = dialog.querySelector("form");
        form.reset();
        form.querySelector("[role=alert]").textContent = "";
        delete form.dataset.preview;
        for (const el of form.querySelectorAll("output,pre")) el.textContent = "";
        const area = form.querySelector("[data-editor]");
        const values = data.record ? JSON.parse(data.record) : {};
        if (area) {
            const editing = Boolean(data.id);
            form.dataset.path = area.dataset.editor + (editing ? "/" + data.id : "");
            form.dataset.method = editing ? "PATCH" : "POST";
            form.dataset.version = data.version || "";
            const title = dialog.querySelector("h2");
            title.dataset.entity ||= title.textContent.trim().replace(/ erstellen$/, "");
            title.textContent = title.dataset.entity + (editing ? " ändern" : data.record ? " kopieren" : " erstellen");
            const status = form.querySelector("[data-status]");
            if (status) {
                status.hidden = !editing;
                status.querySelector("select").disabled = !editing;
                values.state = data.state;
            }
            if (!editing && values.name) values.name += " (Kopie)";
            if (area.dataset.editor === "hypotheses" && !values.scheduled) values.scheduled = Date.now();
        }
        if (data.open === "judge") {
            form.dataset.path = "events/" + data.id + "/evaluate";
            Object.assign(values, {
                version: data.version,
                state: data.state
            });
        }
        if (area || ["judge", "pilot", "proposal"].includes(data.open)) fill(form, values);
        if (data.open === "pilot") {
            pilot(form);
            invalidate(form);
        }
    }
    document.addEventListener("click", e => {
        const b = e.target.closest("[data-add],[data-drop]");
        if (!b) return;
        invalidate(b.form);
        if (b.hasAttribute("data-add")) append(b.closest("[data-collection]"));
        else b.closest(".collection-item").remove();
    });
    document.addEventListener("input", e => invalidate(e.target.form));
    document.addEventListener("change", e => {
        if (!e.target.closest("[data-pilot-form]")) return;
        invalidate(e.target.form);
        if (e.target.name === "mode") pilot(e.target.form);
    });
    return {
        prepare,
        read
    };
})();