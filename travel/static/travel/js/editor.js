// Sends every swap to Django; the server's total is the one shown.
(function () {
  var form = document.getElementById('editor'); if (!form) return;
  var $ = function (id) { return document.getElementById(id); };
  var timer;
  form.addEventListener('change', function (ev) {
    if (ev.target.name !== 'sel') return;
    var row = ev.target.closest('.row'); $('status').textContent = 'Recalculating…';
    fetch(form.dataset.url, { method: 'POST', body: new FormData(form), credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d.error) { $('status').textContent = d.error; return; }
        var rows = form.querySelectorAll('.row');
        d.lines.forEach(function (l, i) { var r = rows[i]; if (!r) return;
          r.querySelector('.lt').textContent = l.total; r.querySelector('.qty').textContent = l.qty; r.querySelector('.when').textContent = l.when; });
        $('total').textContent = d.total; $('remaining').textContent = d.remaining;
        $('issues').innerHTML = ''; d.issues.forEach(function (t) { var p = document.createElement('p'); p.className = 'err'; p.textContent = t; $('issues').appendChild(p); });
        $('save').disabled = !d.valid;
        row.classList.remove('flash'); void row.offsetWidth; row.classList.add('flash');
        $('total').classList.remove('bump'); void $('total').offsetWidth; $('total').classList.add('bump');
        $('status').textContent = 'Total is now ' + d.total + (d.over ? '. Over budget.' : '. Within budget.');
      }).catch(function () { $('status').textContent = 'Could not reach the server. Your last saved total is unchanged.'; });
  });
})();
