// Buttons with data-confirm (e.g. distributed -> fixed drops six days) ask first.
document.addEventListener('click', e => {
  const b = e.target.closest('[data-confirm]');
  if (b && !confirm(b.dataset.confirm)) e.preventDefault();
});
// Live "Still to assign" while typing Block lengths and repeats; the server re-checks on save.
const secs = t => { const m = /^\s*(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*$/.exec(t); return m && (m[1] || m[2]) ? (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 : NaN; };
const hm = s => (s < 0 ? '−' : '') + Math.floor(Math.abs(s) / 3600) + 'h' + String(Math.floor(Math.abs(s) % 3600 / 60)).padStart(2, '0');
document.addEventListener('input', () => {
  const lengths = [...document.querySelectorAll('[data-length]')], repeats = [...document.querySelectorAll('[data-repeat]')];
  const times = v => /^\s*\d+\s*$/.test(v) && +v >= 1 ? +v : NaN;  // as config.length_repeat
  const total = lengths.reduce((sum, el, i) => sum + secs(el.value) * times(repeats[i].value), 0);
  const left = document.getElementById('left');
  left.textContent = 'Still to assign: ' + (isNaN(total) ? '?' : hm(86400 - total));
  left.className = total === 86400 ? 'ok' : 'bad';
});
// Buttons post in the background and the new page is swapped in where you were, not at the top,
// with focus back on what was pressed (or typed in, for Enter in a field).
document.addEventListener('submit', async e => {
  e.preventDefault();
  const form = e.target, y = scrollY, was = document.activeElement;
  // Enter in a text field submits with Save; Safari doesn't focus clicked buttons, so a click
  // on any other button must not send focus back to a field typed in earlier
  const field = e.submitter && e.submitter.value === 'save' && was && was.matches('input:not([type=hidden])') ? was.name : null;
  const action = e.submitter && e.submitter.value;
  // getAttribute: form.action is shadowed by the buttons named "action"
  const r = await fetch(form.getAttribute('action'), {method: 'POST', body: new FormData(form, e.submitter)});
  document.body.replaceWith(new DOMParser().parseFromString(await r.text(), 'text/html').body);
  scrollTo(0, y);
  if (openDistribute()) return;
  const button = v => v && document.querySelector(`button[name="action"]:not([hidden])[value="${CSS.escape(v)}"]`);
  const shift = (v, by) => v && v.replace(/\d+$/, n => Math.max(0, +n + by));
  // ↑/↓ follow the row they moved; a removed row's button is gone, so try the row above
  const moved = /^up-/.test(action) ? shift(action, -1) : /^down-/.test(action) ? shift(action, 1) : null;
  const target = (field && document.querySelector(`[name="${CSS.escape(field)}"]`))
    || button(moved) || button(['cancel', 'replace'].includes(action) ? 'distribute' : action) || button(shift(action, -1))
    || document.getElementById('left');
  target.focus({preventScroll: true});
});
// The Distribute preview is a modal: focus starts on Cancel, and Escape cancels as Cancel does.
function openDistribute() {
  const d = document.getElementById('distribute');
  if (!d) return false;
  d.close();  // rendered open so it shows without JS; showModal() needs it closed
  d.showModal();
  const cancel = d.querySelector('[value="cancel"]');
  d.addEventListener('cancel', e => { e.preventDefault(); cancel.form.requestSubmit(cancel); });
  cancel.focus();
  return true;
}
openDistribute();
// "All" ticks or clears every box beside it.
document.addEventListener('change', e => {
  if (!e.target.matches('[data-check-all]')) return;
  for (const box of e.target.closest('fieldset').querySelectorAll('input[type=checkbox]')) box.checked = e.target.checked;
});
// Balance view: drag a show's segment onto another column, or onto the strip to ungroup it.
document.addEventListener('dragstart', e => {
  const seg = e.target.closest('.seg');
  if (seg) e.dataTransfer.setData('text/plain', JSON.stringify([seg.dataset.show, seg.closest('.bar').dataset.entry]));
});
for (const type of ['dragover', 'dragleave', 'drop']) document.addEventListener(type, e => {
  const zone = e.target.closest('.bar, .out');
  if (!zone) return;
  e.preventDefault();
  zone.classList.toggle('over', type === 'dragover');
  if (type !== 'drop') return;
  const [show, from] = JSON.parse(e.dataTransfer.getData('text/plain'));
  const form = zone.closest('form');
  form.elements['bal.show'].value = show;
  form.elements['bal.from'].value = from;
  form.elements['bal.to'].value = zone.dataset.entry;
  form.requestSubmit(form.querySelector('[value="regroup"]'));
});
// Browse… picks a Library folder on the laptop, as the service sees it.
let browseTarget;
async function browse(path) {
  const f = await (await fetch('/folders?path=' + encodeURIComponent(path))).json();
  const d = document.getElementById('folders'), list = d.querySelector('ul');
  d.dataset.path = f.path;
  d.querySelector('h3').textContent = f.path;
  d.querySelector('.bad').textContent = f.error || '';
  list.replaceChildren(...[...(f.parent ? [{name: '↑ up', path: f.parent}] : []), ...f.dirs].map(dir => {
    const li = document.createElement('li'), b = document.createElement('button');
    b.type = 'button';
    b.textContent = dir.name;
    b.onclick = () => browse(dir.path);
    li.append(b);
    return li;
  }));
  if (!d.open) d.showModal();
}
document.addEventListener('click', e => {
  const t = e.target;
  if (t.matches('[data-browse]')) {
    browseTarget = document.querySelector(`[name="${t.dataset.browse}"]`);
    browse(browseTarget.value || '/media');
  } else if (t.matches('[data-pick]')) {
    browseTarget.value = document.getElementById('folders').dataset.path;
    t.closest('dialog').close();
  } else if (t.matches('[data-close]')) {
    t.closest('dialog').close();
  }
});
