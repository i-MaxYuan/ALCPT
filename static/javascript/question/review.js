function toggle(index) {
    var detail = document.getElementById("detailData" + index);
    var right = document.getElementById("iconRight" + index);
    var down = document.getElementById("iconDown" + index);
    var summary = document.getElementById("summary_Q_content" + index);
    var full = document.getElementById("full_Q_content" + index);
    if (!detail) return;
    var isHidden = detail.hidden;
    detail.hidden = !isHidden;
    if (right) right.hidden = isHidden;
    if (down) down.hidden = !isHidden;
    if (summary) summary.hidden = isHidden;
    if (full) full.hidden = !isHidden;
}

document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-review-toggle]").forEach(function (button) {
        button.addEventListener("click", function () {
            var index = button.getAttribute("data-review-toggle");
            toggle(index);
            button.setAttribute("aria-expanded", String(button.getAttribute("aria-expanded") !== "true"));
        });
    });
});
