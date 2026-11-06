/* Apre l'atleta richiesto nell'URL senza modificare il modulo legacy. */
(function () {
  const params = new URLSearchParams(window.location.search);
  const id = params.get("id");
  if (!id) return;
  let tries = 0;
  const timer = setInterval(() => {
    const row = document.querySelector('#client-list li[data-id="' + CSS.escape(id) + '"]');
    if (row) {
      clearInterval(timer);
      row.click();
      const name = row.querySelector('.client-name-display, .client-name-container span');
      if (name) {
        document.getElementById('athlete-title').textContent = name.textContent;
        document.getElementById('breadcrumb-name').textContent = name.textContent;
      }
    } else if (++tries > 100) {
      clearInterval(timer);
    }
  }, 100);
})();
