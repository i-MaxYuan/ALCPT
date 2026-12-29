(function () {
  "use strict";
  var nextPages = document.currentScript.dataset.nextPages;

  function numericPageItems(pagination) {
    return Array.prototype.slice.call(pagination.querySelectorAll(".page-item")).filter(function (item) {
      var link = item.querySelector(".page-link");
      return link && /^\d+$/.test(link.textContent.trim());
    });
  }

  function setupPagination(pagination) {
    var pageItems = numericPageItems(pagination);
    if (pageItems.length <= 5) return;

    var pageLinks = pageItems.map(function (item) { return item.querySelector(".page-link"); });
    var totalPages = pageLinks.length;
    var currentItem = pageItems.find(function (item) { return item.classList.contains("active"); });
    var currentPage = currentItem ? parseInt(currentItem.textContent.trim(), 10) : 1;
    var startPage = Math.max(1, Math.min(currentPage - 2, totalPages - 4));
    var firstLink = pagination.querySelector(".fa-angle-double-left");
    var lastLink = pagination.querySelector(".fa-angle-double-right");

    function render() {
      pageItems.forEach(function (item, index) {
        var page = index + 1;
        item.hidden = page < startPage || page > startPage + 4;
      });
      if (lastLink) {
        var lastItem = lastLink.closest(".page-item");
        if (lastItem && nextPages) lastItem.setAttribute("aria-label", nextPages);
      }
    }

    if (lastLink) {
      lastLink.addEventListener("click", function (event) {
        event.preventDefault();
        if (startPage >= totalPages - 4) return;
        startPage = Math.min(startPage + 2, totalPages - 4);
        render();
      });
    }
    if (firstLink) {
      firstLink.addEventListener("click", function () {
        startPage = 1;
        render();
      });
    }
    render();
  }

  function init() {
    document.querySelectorAll(".pagination").forEach(setupPagination);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
