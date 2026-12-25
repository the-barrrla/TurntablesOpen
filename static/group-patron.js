/* Покровитель отряда у Мастера (turntables/group_patron.py): что в окнах зависит от кнопки или выбора. Открывает окна и отправляет формы static/factions.js,
   поэтому здесь те же нажатия слушаются следом за ним. */
(function () {
  'use strict';
  var doc = document;
  function $(s, el) { return (el || doc).querySelector(s); }
  function show(el, on) { if (el) el.hidden = !on; }
  function who(dlg) {                    // свой покровитель или связной вписывается рукой, готовый берётся из списка
    var a = $('[data-gpt-who]', dlg), b = $('[data-gpt-npc]', dlg);
    if (a) { show($('[data-gpt-name]', dlg), !a.value); $('[data-gpt-name] input', dlg).required = !a.value; }
    if (b) show($('[data-gpt-cname]', dlg), !b.value);
  }
  function foes(dlg, raw) {              // кого можно отметить у этого покровителя и кто уже отмечен
    var box = $('[data-gpt-foes]', dlg), d = JSON.parse(raw || '{"can": [], "on": []}');
    if (!box) return;
    Array.prototype.forEach.call(box.querySelectorAll('input'), function (i) {
      var can = d.can.indexOf(+i.value) >= 0;
      i.checked = can && d.on.indexOf(+i.value) >= 0; i.disabled = !can; show(i.closest('label'), can);
    });
    show(box, d.can.length > 0);
    show($('[data-gpt-fac]', dlg), !!d.fac);
  }
  doc.addEventListener('change', function (e) { if (e.target.matches && e.target.matches('[data-gpt-who], [data-gpt-npc]')) who(e.target.closest('dialog')); });
  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button');
    if (!b || !b.closest('.gpt')) return;
    var d = b.dataset, dlg = d.fcnFill ? doc.getElementById(d.fcnFill) : b.closest('dialog');
    if (d.dialog === 'gpt-new') who($('#gpt-new'));
    else if (d.fcnFill === 'gpt-card') { who(dlg); $('[name=name]', dlg).readOnly = !d.own; foes(dlg, d.foes); $('[name=feuds]', dlg).value = '1'; }
    else if (d.fcnFill === 'gpt-foes') foes(dlg, d.foes);
    else if (d.fcnFill === 'gpt-perk') show($('[data-gpt-del]', dlg), !!$('[name=perk]', dlg).value);
    else if (d.fcnFill === 'gpt-pay') show($('[data-gpt-heroes]', dlg), !!d.each);
    else if (d.fcnFill === 'gpt-end') show($('[data-gpt-trust]', dlg), !d.self);
    else if (d.fcnFill === 'gpt-settle') {
      show($('[data-gpt-trust]', dlg), !d.self);
      show($('[data-gpt-foe]', dlg), !!d.foe);
      $('[data-gpt-foe] .fcn-lab', dlg).textContent = 'Доверие: ' + d.foe;
      show($('[data-gpt-give]', dlg), !!d.prize);
      $('[data-gpt-prize]', dlg).textContent = 'Награда в общую добычу: ' + d.prize;
    } else if (d.fcnFill === 'gpt-task') {
      var box = $('[data-gpt-ideas] > div', dlg), jobs = JSON.parse(d.jobs || '[]');
      show($('[data-gpt-ideas]', dlg), jobs.length > 0);
      box.replaceChildren.apply(box, jobs.map(function (j) {
        var x = doc.createElement('button');
        x.type = 'button'; x.className = 'btn btn-ghost'; x.textContent = j.title; x.dataset.cond = j.cond; x.dataset.gptIdea = '';
        return x;
      }));
      foes(dlg, d.foes);
    } else if ('gptIdea' in d) {
      $('[name=title]', dlg).value = b.textContent;
      $('[name=cond]', dlg).value = d.cond;
    } else if ('gptDel' in d) {
      var f = b.form, del = doc.createElement('input');
      del.type = 'hidden'; del.name = 'del'; del.value = '1';
      f.appendChild(del); $('[name=t]', f).required = false;
      f.requestSubmit(); del.remove(); $('[name=t]', f).required = true;
    }
  });
})();
