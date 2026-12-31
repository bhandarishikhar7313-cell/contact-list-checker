const $ = id => document.getElementById(id);
// Made-up people and companies. .example addresses are never real; the gmial.com one shows a typo.
const SAMPLE = `Name,Company,Title,Email,Phone
Asha Rao,Northwind Labs,Head of Sales,asha.rao@northwind.example,+91 90000 00001
Vikram Shah,Bluepeak,Founder,vikram@bluepeak.example,
Asha Rao,Northwind Labs,Head of Sales,Asha.Rao@northwind.example,+91 90000 00001
Meera Iyer,Tallgrass,Marketing Lead,meera.iyer@gmial.com,+91 90000 00002
Bluepeak Team,Bluepeak,,info@bluepeak.example,+91 90000 00003
Daniel Cruz,Fernway,Buyer,daniel.cruz@fernway,
Priya Nair,Fernway,Operations Manager,,+91 90000 00004
Omar Haddad,Quillstone,CTO,omar@quillstone.example,+91 90000 00005
"Lin, Grace",Quillstone,HR Manager,grace.lin@quillstone.example,`;
let result = null, show = 'all';

const people = n => n === 1 ? '1 contact' : n.toLocaleString() + ' contacts';
const add = (parent, tag, text, cls) => {
  const el = document.createElement(tag);
  if (text) el.textContent = text;   // textContent, so pasted HTML is never run
  if (cls) el.className = cls;
  return parent.appendChild(el);
};

function fail(message) {
  $('error').textContent = message;
  $('result').hidden = true;
}

async function run() {
  if (!$('list').value.trim()) return fail('Paste a list or choose a CSV file first.');
  const buttons = [$('check'), $('sample'), $('file')];
  buttons.forEach(b => b.disabled = true);
  $('check').textContent = 'Checking...';
  $('error').textContent = '';
  try {
    const reply = await fetch('/api/check', {
      method: 'POST', headers: { 'Content-Type': 'text/plain; charset=utf-8' }, body: $('list').value
    });
    const data = await reply.json();
    if (!reply.ok) return fail(data.error || 'Something went wrong. Try again.');
    result = data; show = 'all';
    $('result').hidden = false;
    draw();
    $('result').focus({ preventScroll: true });
    $('result').scrollIntoView({ block: 'start' });
  } catch {
    fail('Could not reach the server. Try again in a minute.');
  } finally {
    buttons.forEach(b => b.disabled = false);
    $('check').textContent = 'Check list';
  }
}

function draw() {
  const r = result;
  $('headline').textContent = r.ready === r.total ? (r.total === 1 ? 'This contact looks ready' : `All ${people(r.total)} look ready`)
    : `${r.ready.toLocaleString()} of ${people(r.total)} ${r.ready === 1 ? 'looks' : 'look'} ready`;
  $('bar').replaceChildren();
  for (const k of ['ready', 'look', 'fix']) if (r[k]) add($('bar'), 'i', '', k).style.flexGrow = r[k];
  const names = { all: ['All', r.total], fix: ['To fix', r.fix], look: ['To review', r.look], ready: ['Ready', r.ready] };
  document.querySelectorAll('[data-show]').forEach(b => {
    b.textContent = names[b.dataset.show].map(x => x.toLocaleString()).join(' ');
    b.setAttribute('aria-pressed', b.dataset.show === show);
  });
  $('summary').replaceChildren();
  if (r.duplicates) add($('summary'), 'li', `${people(r.duplicates)} with a repeated email`);
  if (r.typos) add($('summary'), 'li', `${people(r.typos)} with a possible typo in the email`);
  if (r.no_email) add($('summary'), 'li', `${people(r.no_email)} with no email`);
  if (r.absent.length) add($('summary'), 'li', `No column found for: ${r.absent.join(', ')}`);

  const list = r.views[show], total = show === 'all' ? r.total : r[show];
  $('rows').replaceChildren();
  for (const c of list) {
    const tr = add($('rows'), 'tr');
    add(tr, 'td', String(c.line));
    const who = add(tr, 'td');
    if (c.name) add(who, 'span', c.name);
    add(who, 'span', c.email || 'no email', 'email');
    const found = add(tr, 'td');
    c.fix.forEach(t => add(found, 'span', t, 'fix-t'));
    c.look.forEach(t => add(found, 'span', t, 'look-t'));
    if (c.status === 'ready') add(found, 'span', 'Ready', 'ready-t');
    if (c.missing.length) add(found, 'span', 'Missing: ' + c.missing.join(', '), 'miss');
  }
  $('more').textContent = !list.length ? 'No contacts here.'
    : total > list.length ? `Showing the first ${list.length} of ${total.toLocaleString()}. The download has all of them.` : '';

  $('gaps').replaceChildren();
  if (r.gaps) {
    const p = add($('gaps'), 'p', `${people(r.gaps)} ${r.gaps === 1 ? 'has' : 'have'} missing details. A data tool such as `);
    const a = add(p, 'a', 'AeroLeads');
    a.href = 'https://aeroleads.com/'; a.rel = 'noopener';
    p.append(' can look up missing emails and phone numbers.');
  }
}

$('check').onclick = run;
$('sample').onclick = () => { $('list').value = SAMPLE; run(); };
$('file').onchange = async e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (!f) return;
  if (f.size > 2e6) return fail('That file is over 2 MB. Split it and try again.');
  $('list').value = await f.text();
  run();
};
document.querySelectorAll('[data-show]').forEach(b => b.onclick = () => { show = b.dataset.show; draw(); });
$('download').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\uFEFF' + result.csv], { type: 'text/csv' }));
  a.download = 'checked-contacts.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
