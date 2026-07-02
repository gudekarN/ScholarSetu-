const searchInput = document.getElementById('doc-search');
const cards = document.querySelectorAll('.doc-card');
const noResults = document.getElementById('no-results');

searchInput.addEventListener('input', function () {
  const query = this.value.trim().toLowerCase();
  let visible = 0;

  cards.forEach(function (card) {
    const name = card.getAttribute('data-name') || '';
    if (name.includes(query)) {
      card.style.display = '';
      visible++;
    } else {
      card.style.display = 'none';
    }
  });

  noResults.style.display = visible === 0 ? 'block' : 'none';
});
