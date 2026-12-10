// Widget: muestra solo las próximas publicaciones. Parámetros: ?n=5&linea=familias
(function () {
  'use strict';
  var q = new URLSearchParams(location.search);
  var n = parseInt(q.get('n') || '5', 10);
  var linea = q.get('linea');
  var hoy;
  try {
    hoy = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  } catch (e) { hoy = new Date().toISOString().slice(0, 10); }
  var visibles = 0;
  document.querySelectorAll('#proximas li').forEach(function (li) {
    var ok = li.dataset.fecha >= hoy && (!linea || li.dataset.linea === linea) && visibles < n;
    li.classList.toggle('oculto', !ok);
    if (ok) visibles++;
  });
  document.querySelector('.vacio').hidden = visibles > 0;
})();
