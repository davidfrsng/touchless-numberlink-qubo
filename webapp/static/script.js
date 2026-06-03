// ====== Sidebar-Navigation ======
const sections = document.querySelectorAll('.section');
const navItems = document.querySelectorAll('.nav-item');

function showSection(name) {
  sections.forEach(s => s.classList.remove('active'));
  navItems.forEach(n => n.classList.remove('active'));
  const sec = document.getElementById('section-' + name);
  if (sec) sec.classList.add('active');
  document.querySelectorAll(`.nav-item[data-section="${name}"]`)
    .forEach(n => n.classList.add('active'));
}

navItems.forEach(item => {
  item.addEventListener('click', e => {
    e.preventDefault();
    showSection(item.dataset.section);
  });
});

document.querySelectorAll('[data-jump]').forEach(el => {
  el.addEventListener('click', e => {
    e.preventDefault();
    showSection(el.dataset.jump);
  });
});

// ====== Instanzen laden ======
let instances = { builtin: [], user: [] };

function prettyBuiltinLabel(p) {
  // "data/4x4/normal/v1" → "4x4 · normal · v1"
  return p.replace(/^data\//, '').replaceAll('/', ' · ');
}

async function loadInstances() {
  const r = await fetch('/api/instances');
  instances = await r.json();
  document.querySelectorAll('[data-instance-select]').forEach(sel => {
    const current = sel.value;
    sel.innerHTML = '';
    if (instances.builtin.length) {
      const og = document.createElement('optgroup');
      og.label = 'Built-in';
      instances.builtin.forEach(i => {
        const o = document.createElement('option');
        o.value = i;
        o.textContent = prettyBuiltinLabel(i);
        og.appendChild(o);
      });
      sel.appendChild(og);
    }
    if (instances.user.length) {
      const og = document.createElement('optgroup');
      og.label = 'Eigene';
      instances.user.forEach(i => {
        const o = document.createElement('option');
        o.value = 'user:' + i;
        o.textContent = i + ' (eigene)';
        og.appendChild(o);
      });
      sel.appendChild(og);
    }
    if (current) sel.value = current;
  });
}
loadInstances();

// ====== Analyse ausführen ======
document.querySelectorAll('.analysis-form').forEach(form => {
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const name = form.dataset.name;
    const data = {};
    new FormData(form).forEach((v, k) => { data[k] = v; });

    const section = form.closest('.section');
    const status = form.querySelector('.run-status');
    const out = section.querySelector('.output');
    const log = out.querySelector('.output-log');
    const imgs = out.querySelector('.output-images');
    const meta = out.querySelector('.output-meta');
    const btn = form.querySelector('button[type=submit]');

    status.textContent = '⏳ läuft...';
    btn.disabled = true;
    out.hidden = false;
    log.textContent = '';
    imgs.innerHTML = '';
    meta.textContent = '';

    try {
      const r = await fetch('/api/run/' + name, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      const res = await r.json();
      meta.textContent =
        `Run ${res.run_id} · ${res.elapsed?.toFixed(2)}s · ` +
        `Exit ${res.returncode}`;
      log.textContent = (res.stdout || '') +
        (res.stderr ? '\n--- STDERR ---\n' + res.stderr : '');
      (res.images || []).forEach(src => {
        const img = document.createElement('img');
        img.src = src + '?t=' + Date.now();
        imgs.appendChild(img);
      });
      status.textContent = res.ok ? '✓ fertig' : '✗ fehlgeschlagen';
    } catch (err) {
      status.textContent = '✗ Netzwerkfehler';
      log.textContent = String(err);
    } finally {
      btn.disabled = false;
    }
  });
});

// ====== Editor ======
const PALETTE = [
  '#F54242', '#4287F5', '#42F54E', '#F5C842', '#A142F5',
  '#42F5E8', '#F542C8', '#F58A42', '#42F58A', '#F5F542',
];

let edState = {
  W: 4, H: 4, C: 3,
  current: 0,
  endpoints: {},  // { color: [[x,y], [x,y]] }
};

function rebuildEditor() {
  edState.W = parseInt(document.getElementById('ed-w').value);
  edState.H = parseInt(document.getElementById('ed-h').value);
  edState.C = parseInt(document.getElementById('ed-c').value);
  edState.current = 0;
  edState.endpoints = {};
  for (let c = 0; c < edState.C; c++) edState.endpoints[c] = [];

  // Palette
  const pal = document.getElementById('ed-palette');
  pal.innerHTML = '';
  for (let c = 0; c < edState.C; c++) {
    const sw = document.createElement('div');
    sw.className = 'palette-color' + (c === 0 ? ' active' : '');
    sw.style.background = PALETTE[c % PALETTE.length];
    sw.textContent = c + 1;
    sw.addEventListener('click', () => {
      edState.current = c;
      pal.querySelectorAll('.palette-color')
        .forEach(p => p.classList.remove('active'));
      sw.classList.add('active');
    });
    pal.appendChild(sw);
  }

  // Grid
  const grid = document.getElementById('ed-grid');
  grid.style.gridTemplateColumns = `repeat(${edState.W}, 50px)`;
  grid.innerHTML = '';
  for (let y = 0; y < edState.H; y++) {
    for (let x = 0; x < edState.W; x++) {
      const cell = document.createElement('div');
      cell.className = 'editor-cell';
      cell.dataset.x = x;
      cell.dataset.y = y;
      cell.addEventListener('click', () => toggleEndpoint(x, y));
      grid.appendChild(cell);
    }
  }
  redraw();
}

function toggleEndpoint(x, y) {
  // Klick: wenn Zelle bereits Endpunkt der current-Farbe → entfernen.
  // Sonst: bei anderer Farbe entfernen, current-Farbe hinzufügen
  // (max 2 pro Farbe).
  const c = edState.current;
  const arr = edState.endpoints[c];
  const idx = arr.findIndex(p => p[0] === x && p[1] === y);

  if (idx >= 0) {
    arr.splice(idx, 1);
  } else {
    // Aus anderer Farbe entfernen
    for (let cc = 0; cc < edState.C; cc++) {
      const i = edState.endpoints[cc].findIndex(p => p[0] === x && p[1] === y);
      if (i >= 0) edState.endpoints[cc].splice(i, 1);
    }
    if (arr.length >= 2) {
      arr.shift();  // ältesten entfernen
    }
    arr.push([x, y]);
  }
  redraw();
}

function redraw() {
  document.querySelectorAll('.editor-cell').forEach(cell => {
    const x = +cell.dataset.x, y = +cell.dataset.y;
    cell.style.background = '#1f1f25';
    cell.style.borderColor = 'var(--border)';
    cell.classList.remove('endpoint');
    cell.textContent = '';
    for (let c = 0; c < edState.C; c++) {
      if (edState.endpoints[c].some(p => p[0] === x && p[1] === y)) {
        cell.style.background = PALETTE[c % PALETTE.length];
        cell.style.borderColor = 'white';
        cell.classList.add('endpoint');
        cell.textContent = c + 1;
        break;
      }
    }
  });
}

document.getElementById('ed-init').addEventListener('click', rebuildEditor);
rebuildEditor();

document.getElementById('ed-save').addEventListener('click', async () => {
  const name = document.getElementById('ed-name').value.trim();
  const status = document.getElementById('ed-status');
  if (!name) { status.textContent = '✗ Name fehlt'; return; }

  // Validierung: jede Farbe genau 2 Endpunkte
  for (let c = 0; c < edState.C; c++) {
    if (edState.endpoints[c].length !== 2) {
      status.textContent =
        `✗ Farbe ${c + 1} braucht genau 2 Endpunkte`;
      return;
    }
  }

  const payload = {
    name, width: edState.W, height: edState.H,
    num_colors: edState.C,
    endpoints: Array.from({ length: edState.C },
                          (_, c) => edState.endpoints[c]),
  };
  status.textContent = '⏳ speichere...';
  const r = await fetch('/api/instances/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const res = await r.json();
  if (res.ok) {
    status.textContent = `✓ gespeichert als ${res.label}`;
    await loadInstances();
  } else {
    status.textContent = '✗ ' + (res.error || 'Fehler');
  }
});
