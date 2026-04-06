(function () {
  // Apply no-right-sidebar modifier so layout.css can expand main content
  var wrapper = document.querySelector('.page-wrapper');
  if (wrapper) {
    wrapper.classList.add('page-wrapper--no-right-sidebar');
  }

  // View toggle: grid ↔ list
  var btnGrid = document.getElementById('btn-grid');
  var btnList = document.getElementById('btn-list');
  var grid = document.getElementById('entries-grid');

  if (btnGrid && btnList && grid) {
    btnGrid.addEventListener('click', function () {
      grid.classList.remove('profile-entries__grid--list');
      btnGrid.classList.add('view-toggle-btn--active');
      btnList.classList.remove('view-toggle-btn--active');
    });

    btnList.addEventListener('click', function () {
      grid.classList.add('profile-entries__grid--list');
      btnList.classList.add('view-toggle-btn--active');
      btnGrid.classList.remove('view-toggle-btn--active');
    });
  }
})();
