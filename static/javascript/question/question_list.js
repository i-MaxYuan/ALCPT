function toggle(index) {
    var detail = document.getElementById("operatorDetail" + index);
    var right = document.getElementById("operatorRight" + index);
    var down = document.getElementById("operatorDown" + index);
    var summary = document.getElementById("operatorSummary" + index);
    var full = document.getElementById("operatorFull" + index);
    if (!detail) return;
    var isHidden = detail.hidden;
    detail.hidden = !isHidden;
    if (right) right.hidden = isHidden;
    if (down) down.hidden = !isHidden;
    if (summary) summary.hidden = isHidden;
    if (full) full.hidden = !isHidden;
}

document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-operator-toggle]").forEach(function (button) {
        button.addEventListener("click", function () {
            var index = button.getAttribute("data-operator-toggle");
            toggle(index);
            button.setAttribute("aria-expanded", String(button.getAttribute("aria-expanded") !== "true"));
        });
    });
});
