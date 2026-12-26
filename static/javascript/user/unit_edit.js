(() => {
    const input = document.getElementById("unit-name");
    const warning = document.getElementById("required-text");

    function validate() {
        const empty = !input.value.trim();
        input.setCustomValidity(empty ? warning.textContent.trim() : "");
        warning.hidden = !empty;
    }

    input.addEventListener("input", validate);
    input.addEventListener("invalid", validate);
    validate();
})();
