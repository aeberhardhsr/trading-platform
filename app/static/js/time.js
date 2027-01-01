"use strict";
const deskTime = (() => {
    const timeZone = document.body.dataset.timezone;
    const display = new Intl.DateTimeFormat("de-CH", {
        timeZone, dateStyle: "medium", timeStyle: "long"
    });
    const wall = new Intl.DateTimeFormat("sv-SE", {
        timeZone, year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", hourCycle: "h23"
    });
    const input = value => wall.format(new Date(value)).replace(" ", "T");

    // Try the offsets on both sides of a clock change and require one exact round trip.
    function utc(text) {
        const naive = Date.parse(text + "Z");
        const candidates = new Set();
        for (const instant of [naive - 86400000, naive, naive + 86400000]) {
            const offset = Date.parse(input(instant) + "Z") - instant;
            const candidate = naive - offset;
            if (input(candidate) === text) candidates.add(candidate);
        }
        if (candidates.size !== 1) throw new Error("Diese Ortszeit ist wegen der Zeitumstellung ungültig oder mehrdeutig. Bitte eine andere Uhrzeit wählen.");
        return new Date([...candidates][0]).toISOString();
    }

    function detail(value) {
        if (typeof value === "string" && /^\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value)) {
            const date = new Date(value.replace(" ", "T"));
            if (Number.isFinite(date.getTime())) return display.format(date);
        }
        return String(value);
    }
    return {input, utc, detail};
})();
