// Small enhancements only. The site works without this file.
(function () {
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var items = document.querySelectorAll('.reveal');
  if (!('IntersectionObserver' in window) || reduce) { items.forEach(function (e) { e.classList.add('in'); }); }
  else {
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }); }, { threshold: 0.15 });
    items.forEach(function (e) { io.observe(e); });
  }
  var form = document.getElementById('planner');
  if (form) form.addEventListener('submit', function () {
    document.getElementById('go').disabled = true; document.getElementById('loading').hidden = false;
  });
  window.addEventListener('pageshow', function () { var g = document.getElementById('go'); if (g) { g.disabled = false; } });
})();
