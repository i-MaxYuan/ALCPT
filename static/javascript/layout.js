(function () {
  "use strict";

  window.navbarFocused = function (id) {
    var focus = document.getElementById(id);
    if (focus) {
      focus.style.color = "rgb(255, 130, 0)";
    }
  };

  document.querySelectorAll(".prompt").forEach(function (prompt) {
    window.setTimeout(function () {
      prompt.classList.add("is-hidden");
    }, 4000);
  });

  document.querySelectorAll("[data-language-switch]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();
      var language = link.getAttribute("data-language-switch");
      var path = window.location.pathname.replace(/^\/(?:zh|en-us)(?=\/|$)/, "") || "/";
      // LocaleMiddleware uses this preference on links without a language prefix.
      document.cookie = "django_language=" + encodeURIComponent(language) +
        "; Path=/; SameSite=Lax" + (window.location.protocol === "https:" ? "; Secure" : "");
      window.location.assign("/" + language + path + window.location.search + window.location.hash);
    });
  });

  document.querySelectorAll("[data-navigation-url]").forEach(function (element) {
    element.addEventListener("click", function () {
      window.location.assign(element.getAttribute("data-navigation-url"));
    });
  });

  function setupSidebar() {
    var body = document.body;
    var sidebar = document.getElementById("sidebar");
    var toggle = document.getElementById("sidebarCollapse");
    var dismiss = document.getElementById("dismiss");
    var overlay = document.querySelector(".overlay");
    if (!body || !sidebar || !toggle) return;
    body.classList.add("layout-ready");

    // Keep only one top-level sidebar group open at a time.  Bootstrap's
    // data-parent handling is not reliable when the drawer contains nested
    // collapses, so close sibling groups before the clicked group opens.
    var groupToggles = Array.prototype.slice.call(
      sidebar.querySelectorAll('.sidebar-menu > .sidebar-section > .sidebar-section-toggle[data-toggle="collapse"]')
    );
    function collapseOtherGroups(currentToggle) {
      groupToggles.forEach(function (groupToggle) {
        if (groupToggle === currentToggle) return;
        var targetSelector = groupToggle.getAttribute("href");
        if (!targetSelector || targetSelector.charAt(0) !== "#") return;
        var target = document.querySelector(targetSelector);
        if (!target || !target.classList.contains("show")) return;
        if (window.jQuery && window.jQuery.fn && window.jQuery.fn.collapse) {
          window.jQuery(target).collapse("hide");
        } else {
          target.classList.remove("show");
          groupToggle.classList.add("collapsed");
          groupToggle.setAttribute("aria-expanded", "false");
        }
      });
    }
    groupToggles.forEach(function (groupToggle) {
      groupToggle.addEventListener("click", function () {
        collapseOtherGroups(groupToggle);
      }, true);
    });

    if (body.classList.contains("dashboard-home")) {
      body.classList.add("sidebar-collapsed");
      body.classList.remove("sidebar-open");
    }

    function closeSidebar() {
      body.classList.remove("sidebar-open");
      body.classList.add("sidebar-collapsed");
      sidebar.classList.remove("active");
      if (overlay) overlay.classList.remove("active");
      toggle.setAttribute("aria-expanded", "false");
    }

    toggle.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation();
      if (body.classList.contains("dashboard-home")) {
        var open = body.classList.toggle("sidebar-open");
        body.classList.toggle("sidebar-collapsed", !open);
        sidebar.classList.toggle("active", open);
        if (overlay) overlay.classList.toggle("active", open && window.innerWidth <= 800);
        toggle.setAttribute("aria-expanded", String(open));
      } else {
        var open = sidebar.classList.toggle("active");
        if (overlay) overlay.classList.toggle("active", open);
        toggle.setAttribute("aria-expanded", String(open));
      }
    }, true);
    if (dismiss) dismiss.addEventListener("click", closeSidebar);
    if (overlay) overlay.addEventListener("click", closeSidebar);
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && sidebar.classList.contains("active")) {
        closeSidebar();
        toggle.focus();
      }
    });
    document.addEventListener("click", function (event) {
      var sidebarIsOpen = body.classList.contains("sidebar-open") || sidebar.classList.contains("active");
      if (!sidebarIsOpen) return;
      if (sidebar.contains(event.target) || toggle.contains(event.target)) return;
      closeSidebar();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupSidebar);
  } else {
    setupSidebar();
  }

  if (!window.jQuery) {
    return;
  }

  window.jQuery(function () {});
})();
