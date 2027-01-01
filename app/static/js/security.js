"use strict";
const security = (() => {
    let pending = null;

    function stepUp() {
        if (pending) return pending;
        const dialog = document.getElementById("reauth");
        const form = dialog.querySelector("form");
        const input = form.elements.namedItem("otp");
        const submit = form.querySelector(".primary");
        const alert = form.querySelector("[role=alert]");
        alert.textContent = "";
        form.reset();
        submit.disabled = false;
        dialog.showModal();
        input.focus();
        pending = new Promise(resolve => {
            let verified = false;
            async function verify(e) {
                e.preventDefault();
                e.stopPropagation();
                if (submit.disabled) return;
                submit.disabled = true;
                alert.textContent = "";
                try {
                    await send("auth/reauth", {
                        otp: input.value
                    });
                    verified = true;
                    dialog.close();
                } catch (error) {
                    alert.textContent = error.message;
                    input.select();
                } finally {
                    submit.disabled = false;
                }
            }
            form.addEventListener("submit", verify);
            dialog.addEventListener("close", () => {
                form.removeEventListener("submit", verify);
                form.reset();
                pending = null;
                resolve(verified);
            }, {
                once: true
            });
        });
        return pending;
    }

    function deviceStage(form, factor = null) {
        form.reset();
        form.dataset.path = factor ? "auth/change-device" : "auth/device-factor";
        const current = form.querySelector("[data-current-device]");
        const next = form.querySelector("[data-new-device]");
        for (const block of [current, next]) {
            block.hidden = block === (factor ? current : next);
            for (const input of block.querySelectorAll("input")) input.disabled = block.hidden;
        }
        form.querySelector("[role=alert]").textContent = "";
        form.querySelector(".primary").textContent = factor ? "Gerät wechseln" : "QR-Code anzeigen";
        next.querySelector("details").open = false;
        next.querySelector("code").textContent = factor?.key || "";
        next.querySelector("[name=challenge]").value = factor?.challenge || "";
        const img = next.querySelector("img");
        if (factor) {
            img.src = factor.qr;
            next.querySelector("[name=otp]").focus();
        } else img.removeAttribute("src");
    }

    document.addEventListener("close", e => {
        if (e.target.id === "device") deviceStage(e.target.querySelector("form"));
        if (e.target.id === "recovery-code") {
            e.target.querySelector("[data-recovery]").textContent = "";
            location.reload();
        }
    }, true);

    function recovery(code) {
        const dialog = document.getElementById("recovery-code");
        dialog.querySelector("[data-recovery]").textContent = code;
        dialog.showModal();
    }
    return {
        stepUp,
        deviceStage,
        recovery
    };
})();