"use strict";
// Delegate events because the live stream replaces the chart along with the dashboard.
(() => {
    const amount = new Intl.NumberFormat("de-CH", {minimumFractionDigits: 2, maximumFractionDigits: 8});
    const samples = chart => chart.samples ??= JSON.parse(chart.dataset.samples);

    function show(chart, index) {
        const [x, y, time, value] = samples(chart)[index];
        const line = chart.querySelector(".cursor-line");
        const tip = chart.querySelector(".chart-tip");
        const label = amount.format(value).replaceAll("'", "’") + " USDT";
        const date = deskTime.detail(time);
        chart.setAttribute("aria-valuenow", index);
        chart.setAttribute("aria-valuetext", date + ", " + label);
        line.style.left = x / 10 + "%";
        line.firstElementChild.style.top = y / 2.5 + "%";
        tip.querySelector("time").textContent = date;
        tip.querySelector("strong").textContent = label;
        line.hidden = tip.hidden = false;
        const width = chart.clientWidth;
        const anchor = x / 1000 * width;
        const preferred = x < 500 ? anchor + 10 : anchor - tip.offsetWidth - 10;
        tip.style.left = Math.max(0, Math.min(width - tip.offsetWidth, preferred)) + "px";
        tip.classList.toggle("below", y < 100);
    }

    function point(event) {
        const chart = event.target.closest("[data-samples]");
        if (!chart) return;
        const bounds = chart.getBoundingClientRect();
        const x = (event.clientX - bounds.left) * 1000 / bounds.width;
        const rows = samples(chart);
        const index = rows.reduce((best, row, i) =>
            Math.abs(row[0] - x) <= Math.abs(rows[best][0] - x) ? i : best, 0);
        show(chart, index);
    }

    function hide(chart) {
        chart.querySelector(".cursor-line").hidden = true;
        chart.querySelector(".chart-tip").hidden = true;
    }
    document.addEventListener("pointerover", point);
    document.addEventListener("pointermove", point);
    document.addEventListener("pointerdown", point);
    document.addEventListener("pointerout", e => {
        const chart = e.target.closest("[data-samples]");
        if (chart && !chart.contains(e.relatedTarget)) hide(chart);
    });
    document.addEventListener("focusin", e => {
        if (e.target.matches("[data-samples]")) show(e.target, Number(e.target.getAttribute("aria-valuenow")));
    });
    document.addEventListener("focusout", e => {
        if (e.target.matches("[data-samples]")) hide(e.target);
    });
    document.addEventListener("keydown", e => {
        const chart = e.target;
        if (!chart.matches("[data-samples]")) return;
        if (e.key === "Escape") return hide(chart);
        const index = Number(chart.getAttribute("aria-valuenow"));
        const last = samples(chart).length - 1;
        const keys = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: last};
        if (!Object.hasOwn(keys, e.key)) return;
        e.preventDefault();
        show(chart, Math.max(0, Math.min(last, keys[e.key])));
    });
})();
