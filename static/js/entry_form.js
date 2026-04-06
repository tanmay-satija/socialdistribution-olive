"use strict";

(function () {

  /* ── Segmented control (content format) ── */

  var segBtns   = document.querySelectorAll('.seg-btn');
  var ctInput   = document.getElementById('content_type_input');
  var textArea  = document.getElementById('text-content');
  var imageArea = document.getElementById('image-content');

  function isImageFormat(format) {
    return format === 'application/base64' ||
           format.indexOf('image/') === 0;
  }

  function activateFormat(format) {
    segBtns.forEach(function (b) {
      b.classList.toggle('seg-btn--active', b.dataset.format === format);
    });
    ctInput.value = format;
    if (isImageFormat(format)) {
      textArea.hidden  = true;
      imageArea.hidden = false;
    } else {
      textArea.hidden  = false;
      imageArea.hidden = true;
    }
  }

  segBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activateFormat(btn.dataset.format);
    });
  });

  /* ── Visibility pill group ── */

  var visBtns  = document.querySelectorAll('.vis-btn');
  var visInput = document.getElementById('visibility_input');

  function activateVisibility(value) {
    visBtns.forEach(function (b) {
      b.classList.toggle('vis-btn--active', b.dataset.value === value);
    });
    visInput.value = value;
  }

  visBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activateVisibility(btn.dataset.value);
    });
  });

  /* ── Restore initial state for edit mode ── */

  var initialFormat     = ctInput  ? ctInput.value  : 'text/plain';
  var initialVisibility = visInput ? visInput.value : 'PUBLIC';

  activateFormat(initialFormat);
  activateVisibility(initialVisibility);

  /* ── Image drop zone: convert file → base64 → content textarea ── */

  var dropZone   = document.getElementById('drop-zone');
  var fileInput  = dropZone ? dropZone.querySelector('.image-drop-zone__input') : null;
  var contentTa  = document.getElementById('id_content');

  if (fileInput && contentTa) {
    fileInput.addEventListener('change', function () {
      var file = fileInput.files[0];
      if (!file) { return; }
      var reader = new FileReader();
      reader.onload = function (e) {
        var dataUrl = e.target.result;
        var base64  = dataUrl.split(',')[1] || '';
        contentTa.value = base64;
        var mime;
        if (file.type === 'image/png')  { mime = 'image/png;base64'; }
        else if (file.type === 'image/jpeg') { mime = 'image/jpeg;base64'; }
        else { mime = 'application/base64'; }
        ctInput.value = mime;
      };
      reader.readAsDataURL(file);
    });
  }

  /* ── Drag-and-drop feedback ── */

  if (dropZone) {
    dropZone.addEventListener('dragover', function (e) {
      e.preventDefault();
      dropZone.style.borderColor = 'var(--color-primary-action)';
    });

    dropZone.addEventListener('dragleave', function () {
      dropZone.style.borderColor = '';
    });

    dropZone.addEventListener('drop', function (e) {
      e.preventDefault();
      dropZone.style.borderColor = '';
      var files = e.dataTransfer.files;
      if (files.length && fileInput) {
        /* Assign dropped files to the input and fire change */
        var dt = new DataTransfer();
        dt.items.add(files[0]);
        fileInput.files = dt.files;
        fileInput.dispatchEvent(new Event('change'));
      }
    });
  }

})();
