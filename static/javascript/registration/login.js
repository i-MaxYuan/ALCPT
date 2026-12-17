(function () {
  "use strict";

  function setupCaptcha() {
    var wrapper = document.querySelector(".captcha-wrapper");
    if (!wrapper) return;

    var input = wrapper.querySelector("#id_captcha_1");
    var hiddenKey = wrapper.querySelector("#id_captcha_0");
    var image = wrapper.querySelector("img");
    var refreshButton = document.querySelector("[data-captcha-refresh]");

    if (input) {
      input.classList.add("input-field");
      input.placeholder = wrapper.dataset.placeholder || "";
    }
    function refreshCaptcha() {
      var refreshUrl = wrapper.dataset.refreshUrl;
      if (!refreshUrl) {
        if (image) image.src = image.src.split("?")[0] + "?t=" + Date.now();
        return;
      }

      window.fetch(refreshUrl, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
        credentials: "same-origin"
      })
        .then(function (response) {
          if (!response.ok) throw new Error("Captcha refresh failed");
          return response.json();
        })
        .then(function (data) {
          if (hiddenKey && data.key) hiddenKey.value = data.key;
          if (data.image_url && image) image.src = data.image_url;
          if (input) { input.value = ""; input.focus(); }
        })
        .catch(function () {
          if (image) image.src = image.src.split("?")[0] + "?t=" + Date.now();
        });
    }

    if (refreshButton) refreshButton.addEventListener("click", refreshCaptcha);

    if (image) {
      image.tabIndex = 0;
      image.setAttribute("role", "button");
      image.setAttribute("aria-label", wrapper.dataset.refreshLabel || "Refresh verification code");
      image.addEventListener("click", refreshCaptcha);
      image.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          refreshCaptcha();
        }
      });
    }
  }

  function setupPasswordToggles() {
    document.querySelectorAll(".toggle-password").forEach(function (button) {
      button.addEventListener("click", function () {
        var target = document.getElementById(button.dataset.target);
        if (!target) return;

        var showPassword = target.type === "password";
        var icon = button.querySelector("i");
        target.type = showPassword ? "text" : "password";
        button.setAttribute("aria-pressed", String(showPassword));
        button.setAttribute("aria-label", showPassword ? button.dataset.hideLabel : button.dataset.showLabel);
        if (icon) {
          icon.classList.toggle("bi-eye", showPassword);
          icon.classList.toggle("bi-eye-slash", !showPassword);
        }
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    setupCaptcha();
    setupPasswordToggles();
  });
})();
