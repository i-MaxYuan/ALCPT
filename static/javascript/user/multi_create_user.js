(function () {
    "use strict";
    var file = document.getElementById("users_file");
    var form = file.form;
    var label = form.querySelector('label[for="users_file"]');
    var placeholder = label.textContent;
    var error = document.getElementById("privilege_invalid");

    function update() {
        var hasRole = !!form.querySelector('input[type="checkbox"]:checked');
        label.textContent = file.files.length ? file.files[0].name : placeholder;
        error.style.display = hasRole ? "none" : "block";
        form.querySelectorAll('button[type="submit"]').forEach(function (button) {
            button.disabled = !hasRole || !file.files.length;
        });
    }

    form.addEventListener("change", update);
    update();
})();
