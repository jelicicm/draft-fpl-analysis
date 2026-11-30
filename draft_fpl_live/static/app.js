// Keep opened matchups and player breakdowns open across htmx refreshes.
let openIds = [];

document.addEventListener('htmx:beforeSwap', () => {
  openIds = [...document.querySelectorAll('#board details[open]')].map(d => d.id);
});

document.addEventListener('htmx:afterSwap', () => {
  for (const id of openIds) {
    const el = document.getElementById(id);
    if (el) el.open = true;
  }
});
