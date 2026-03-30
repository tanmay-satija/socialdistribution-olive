"use strict";

/**
 * Shared utility helpers for SocialDistribution frontend.
 */

(function (window) {

  /**
   * Extract up to two initials from a display name.
   * "Alice Bob" -> "AB", "alice" -> "A"
   */
  function getInitials(name) {
    if (!name) {
      return "?";
    }
    const parts = name.trim().split(/\s+/);
    if (parts.length >= 2) {
      return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    }
    return parts[0][0].toUpperCase();
  }

  /**
   * Populate avatar initials for all .avatar elements with data-name.
   * Falls back to initials when no <img> child is present or image fails.
   */
  function initAvatars() {
    const avatars = document.querySelectorAll(".avatar[data-name]");
    avatars.forEach(function (el) {
      const name = el.getAttribute("data-name");
      const img = el.querySelector(".avatar__img");
      let initialsEl = el.querySelector(".avatar__initials");

      if (!initialsEl) {
        initialsEl = document.createElement("span");
        initialsEl.className = "avatar__initials";
        initialsEl.textContent = getInitials(name);
        initialsEl.setAttribute("aria-hidden", "true");
        el.appendChild(initialsEl);
      }

      if (img) {
        initialsEl.style.display = "none";
        img.addEventListener("error", function () {
          img.style.display = "none";
          initialsEl.style.display = "";
        });
      }
    });
  }

  /**
   * Convert an ISO date string to a relative time string.
   * "2024-03-15T10:30:00Z" -> "3 hours ago"
   */
  function relativeTime(dateStr) {
    if (!dateStr) {
      return "";
    }
    const date = new Date(dateStr);
    const now = new Date();
    const seconds = Math.floor((now - date) / 1000);

    if (seconds < 0) {
      return "just now";
    }

    const intervals = [
      { label: "year", seconds: 31536000 },
      { label: "month", seconds: 2592000 },
      { label: "week", seconds: 604800 },
      { label: "day", seconds: 86400 },
      { label: "hour", seconds: 3600 },
      { label: "minute", seconds: 60 }
    ];

    for (const interval of intervals) {
      const count = Math.floor(seconds / interval.seconds);
      if (count >= 1) {
        return count + " " + interval.label + (count > 1 ? "s" : "") + " ago";
      }
    }

    return "just now";
  }

  /**
   * Convert all [data-timestamp] elements to relative time strings.
   */
  function initRelativeTimestamps() {
    const elements = document.querySelectorAll("[data-timestamp]");
    elements.forEach(function (el) {
      const ts = el.getAttribute("data-timestamp");
      const relative = relativeTime(ts);
      if (relative) {
        el.textContent = relative;
        el.setAttribute("title", el.getAttribute("data-timestamp-full") || ts);
      }
    });
  }

  /**
   * Copy text to clipboard using the Clipboard API with execCommand fallback.
   */
  function copyToClipboard(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    const tmp = document.createElement("textarea");
    tmp.value = text;
    tmp.style.position = "fixed";
    tmp.style.opacity = "0";
    document.body.appendChild(tmp);
    tmp.select();
    document.execCommand("copy");
    document.body.removeChild(tmp);
    return Promise.resolve();
  }

  /**
   * Initialize copy-link buttons.
   */
  function initCopyButtons() {
    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const targetId = btn.getAttribute("data-copy-target");
        const input = document.getElementById(targetId);
        if (!input) {
          return;
        }
        const original = btn.textContent;
        copyToClipboard(input.value).then(function () {
          btn.textContent = "Copied!";
          setTimeout(function () {
            btn.textContent = original;
          }, 2000);
        });
      });
    });

    document.querySelectorAll("[data-copy-link]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const link = btn.getAttribute("data-copy-link");
        const original = btn.textContent;
        copyToClipboard(link).then(function () {
          btn.textContent = "Copied!";
          setTimeout(function () {
            btn.textContent = original;
          }, 2000);
        });
      });
    });
  }

  window.SDUtils = {
    getInitials: getInitials,
    relativeTime: relativeTime,
    copyToClipboard: copyToClipboard,
    initAvatars: initAvatars,
    initRelativeTimestamps: initRelativeTimestamps,
    initCopyButtons: initCopyButtons
  };

  document.addEventListener("DOMContentLoaded", function () {
    initAvatars();
    initRelativeTimestamps();
    initCopyButtons();
  });

})(window);
