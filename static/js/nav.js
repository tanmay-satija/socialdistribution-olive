"use strict";

/**
 * Mobile navigation toggle for the sidebar.
 */

(function () {

  const toggle = document.getElementById("nav-toggle");
  const sidebar = document.getElementById("sidebar");
  const overlay = document.getElementById("layout-overlay");

  if (!toggle || !sidebar) {
    return;
  }

  function openNav() {
    sidebar.classList.add("sidebar--open");
    toggle.classList.add("nav-toggle--open");
    toggle.setAttribute("aria-expanded", "true");
    if (overlay) {
      overlay.classList.add("layout__overlay--visible");
    }
    document.body.style.overflow = "hidden";
  }

  function closeNav() {
    sidebar.classList.remove("sidebar--open");
    toggle.classList.remove("nav-toggle--open");
    toggle.setAttribute("aria-expanded", "false");
    if (overlay) {
      overlay.classList.remove("layout__overlay--visible");
    }
    document.body.style.overflow = "";
  }

  toggle.addEventListener("click", function () {
    const isOpen = sidebar.classList.contains("sidebar--open");
    if (isOpen) {
      closeNav();
    } else {
      openNav();
    }
  });

  if (overlay) {
    overlay.addEventListener("click", closeNav);
  }

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && sidebar.classList.contains("sidebar--open")) {
      closeNav();
      toggle.focus();
    }
  });

  window.addEventListener("resize", function () {
    if (window.innerWidth > 768 && sidebar.classList.contains("sidebar--open")) {
      closeNav();
    }
  });

})();
