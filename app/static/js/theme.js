(() => {
    let mode;
    try {
        mode = localStorage.getItem("alpina.theme");
    } catch {}
    document.documentElement.dataset.theme = mode === "dark" ? "dark" : "light";
})();