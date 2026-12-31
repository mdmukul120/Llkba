// VoiceZ Pro front-end
// Stock voices  -> /api/tts   (Google Gemini TTS, WAV)
// Cloned voices -> /api/eleven (ElevenLabs: clone / speak / delete, MP3)

const VOICES = [
  { id: 'Achernar', bn: 'শিউলি', g: 'f' }, { id: 'Vindemiatrix', bn: 'মরিয়ম', g: 'f' },
  { id: 'Despina', bn: 'মায়া', g: 'f' }, { id: 'Sulafat', bn: 'আনিকা', g: 'f' },
  { id: 'Gacrux', bn: 'অপর্ণা', g: 'f' }, { id: 'Callirrhoe', bn: 'ঝুমুর', g: 'f' },
  { id: 'Erinome', bn: 'তিথি', g: 'f' }, { id: 'Kore', bn: 'ফারজানা', g: 'f' },
  { id: 'Aoede', bn: 'বৃষ্টি', g: 'f' }, { id: 'Pulcherrima', bn: 'নুসরাত', g: 'f' },
  { id: 'Autonoe', bn: 'জোনাকি', g: 'f' }, { id: 'Leda', bn: 'ঐশী', g: 'f' },
  { id: 'Zephyr', bn: 'চৈতি', g: 'f' }, { id: 'Laomedeia', bn: 'লাবণ্য', g: 'f' },
  { id: 'Enceladus', bn: 'নিবিড়', g: 'm' }, { id: 'Algieba', bn: 'আরিয়ান', g: 'm' },
  { id: 'Umbriel', bn: 'শুভ', g: 'm' }, { id: 'Schedar', bn: 'তানভীর', g: 'm' },
  { id: 'Algenib', bn: 'জাহাঙ্গীর', g: 'm' }, { id: 'Charon', bn: 'কামাল', g: 'm' },
  { id: 'Rasalgethi', bn: 'ইমরান', g: 'm' }, { id: 'Sadaltager', bn: 'হাশেম', g: 'm' },
  { id: 'Iapetus', bn: 'রায়হান', g: 'm' }, { id: 'Achird', bn: 'রাকিব', g: 'm' },
  { id: 'Zubenelgenubi', bn: 'সজীব', g: 'm' }, { id: 'Orus', bn: 'ফয়সাল', g: 'm' },
  { id: 'Alnilam', bn: 'মাহবুব', g: 'm' }, { id: 'Sadachbia', bn: 'অয়ন', g: 'm' },
  { id: 'Puck', bn: 'তূর্য', g: 'm' }, { id: 'Fenrir', bn: 'রাফি', g: 'm' },
];

const $ = (id) => document.getElementById(id);
const KEYS = { gemini: 'voicez.gemini', eleven: 'voicez.eleven', clones: 'voicez.clones' };
const MAX_SAMPLE = 3 * 1024 * 1024;

const state = {
  mode: 'stock',          // 'stock' | 'clone'
  gender: 'all',
  voice: 'Kore',          // stock voice id
  cloneId: null,          // selected ElevenLabs voice id
  clones: JSON.parse(localStorage.getItem(KEYS.clones) || '[]'),
  sample: null,           // { base64, mime, name }
  history: [],
  lastUrl: null,
};

// ---------- helpers ----------
function setStatus(msg, kind = '') {
  const el = $('status');
  el.textContent = msg;
  el.className = 'status' + (kind ? ' ' + kind : '');
}
function bindKey(inputId, storageKey) {
  const input = $(inputId);
  input.value = localStorage.getItem(storageKey) || '';
  input.addEventListener('change', () => {
    const v = input.value.trim();
    if (v) localStorage.setItem(storageKey, v); else localStorage.removeItem(storageKey);
  });
}
const blobToBase64 = (blob) => new Promise((resolve, reject) => {
  const r = new FileReader();
  r.onload = () => resolve(String(r.result).split(',')[1]);
  r.onerror = reject;
  r.readAsDataURL(blob);
});
async function readError(res) {
  try { return (await res.json()).error || `ত্রুটি (${res.status})`; } catch { return `ত্রুটি (${res.status})`; }
}

// ---------- keys ----------
bindKey('geminiKey', KEYS.gemini);
bindKey('elevenKey', KEYS.eleven);
document.querySelectorAll('[data-toggle]').forEach((b) => b.addEventListener('click', () => {
  const inp = $(b.dataset.toggle);
  const show = inp.type === 'password';
  inp.type = show ? 'text' : 'password';
  b.textContent = show ? 'লুকান' : 'দেখান';
}));
$('forgetKeys').addEventListener('click', () => {
  localStorage.removeItem(KEYS.gemini);
  localStorage.removeItem(KEYS.eleven);
  $('geminiKey').value = '';
  $('elevenKey').value = '';
  setStatus('সব API কী মুছে ফেলা হয়েছে।', 'ok');
});

// ---------- mode tabs ----------
document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => {
  state.mode = t.dataset.mode;
  document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('active', x === t));
  $('pane-stock').hidden = state.mode !== 'stock';
  $('pane-clone').hidden = state.mode !== 'clone';
  setStatus('');
}));

// ---------- stock voices ----------
function renderVoices() {
  const box = $('voices');
  box.innerHTML = '';
  VOICES.filter((v) => state.gender === 'all' || v.g === state.gender).forEach((v) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'voice' + (v.id === state.voice ? ' selected' : '');
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', String(v.id === state.voice));
    b.innerHTML = `<span class="vn">${v.bn}</span><span class="vi">${v.id}</span><span class="vg">${v.g === 'f' ? 'নারী' : 'পুরুষ'}</span>`;
    b.addEventListener('click', () => { state.voice = v.id; renderVoices(); });
    box.appendChild(b);
  });
}
document.querySelectorAll('.seg-btn').forEach((b) => b.addEventListener('click', () => {
  state.gender = b.dataset.gender;
  document.querySelectorAll('.seg-btn').forEach((x) => x.classList.toggle('active', x === b));
  renderVoices();
}));
renderVoices();

// ---------- text counter ----------
const updateCount = () => { $('count').textContent = `${$('text').value.length} / 1500`; };
$('text').addEventListener('input', updateCount);
updateCount();

// ---------- sliders ----------
[['stability', 'v-stability'], ['similarity', 'v-similarity'], ['style2', 'v-style']].forEach(([id, out]) => {
  const inp = $(id), o = $(out);
  const sync = () => { o.textContent = inp.value + '%'; };
  inp.addEventListener('input', sync);
  sync();
});

// ---------- cloned voices ----------
function saveClones() { localStorage.setItem(KEYS.clones, JSON.stringify(state.clones)); }
function renderClones() {
  const box = $('cloneList');
  box.innerHTML = '';
  if (!state.clones.length) {
    box.innerHTML = '<div class="empty">এখনো কোনো কণ্ঠ ক্লোন হয়নি।</div>';
    return;
  }
  state.clones.forEach((c) => {
    const row = document.createElement('div');
    row.className = 'clone-item' + (c.id === state.cloneId ? ' selected' : '');
    row.innerHTML = `<div class="meta"><b></b><small>${new Date(c.created).toLocaleDateString('bn-BD')}</small></div>
      <button class="danger" type="button">মুছুন</button>`;
    row.querySelector('b').textContent = c.name;
    row.addEventListener('click', (e) => {
      if (e.target.closest('button')) return;
      state.cloneId = c.id;
      renderClones();
    });
    row.querySelector('button').addEventListener('click', () => removeClone(c));
    box.appendChild(row);
  });
}
async function removeClone(c) {
  if (!confirm(`“${c.name}” কণ্ঠটি ElevenLabs থেকেও মুছবেন?`)) return;
  const key = $('elevenKey').value.trim();
  if (key.length < 20) return setStatus('মুছতে ElevenLabs API key দিন।', 'error');
  try {
    const res = await fetch('/api/eleven', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'delete', apiKey: key, voiceId: c.id }),
    });
    if (!res.ok) throw new Error(await readError(res));
    state.clones = state.clones.filter((x) => x.id !== c.id);
    if (state.cloneId === c.id) state.cloneId = null;
    saveClones(); renderClones();
    setStatus('কণ্ঠ মুছে ফেলা হয়েছে।', 'ok');
  } catch (err) {
    setStatus(err.message, 'error');
  }
}
renderClones();

$('dropzone').addEventListener('dragover', (e) => e.preventDefault());
$('dropzone').addEventListener('drop', (e) => {
  e.preventDefault();
  if (e.dataTransfer.files[0]) pickFile(e.dataTransfer.files[0]);
});
$('cloneFile').addEventListener('change', (e) => { if (e.target.files[0]) pickFile(e.target.files[0]); });

function pickFile(file) {
  if (!file.type.startsWith('audio/')) return setStatus('শুধু অডিও ফাইল দিন।', 'error');
  if (file.size > MAX_SAMPLE) return setStatus('ফাইল ৩ MB-এর মধ্যে রাখুন।', 'error');
  state.sample = { file };
  $('fileLabel').textContent = `✓ ${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
  if (!$('cloneName').value.trim()) $('cloneName').value = file.name.replace(/\.[^.]+$/, '').slice(0, 60);
  setStatus('');
}

$('cloneBtn').addEventListener('click', async () => {
  const key = $('elevenKey').value.trim();
  if (key.length < 20) return setStatus('কণ্ঠ ক্লোনের জন্য ElevenLabs API key দিন।', 'error');
  if (!state.sample) return setStatus('প্রথমে একটি নমুনা অডিও বাছাই করুন।', 'error');
  if (!$('consent').checked) return setStatus('সম্মতির বক্সে টিক দিন।', 'error');
  const name = $('cloneName').value.trim() || 'আমার কণ্ঠ';
  const btn = $('cloneBtn');
  btn.disabled = true;
  setStatus('কণ্ঠ ক্লোন হচ্ছে… কিছুক্ষণ সময় লাগতে পারে।');
  try {
    const audioBase64 = await blobToBase64(state.sample.file);
    const res = await fetch('/api/eleven', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        action: 'clone', apiKey: key, name, consent: true,
        mime: state.sample.file.type, audioBase64,
      }),
    });
    if (!res.ok) throw new Error(await readError(res));
    const d = await res.json();
    state.clones.unshift({ id: d.voice_id, name: d.name, created: Date.now() });
    state.cloneId = d.voice_id;
    saveClones(); renderClones();
    state.sample = null;
    $('fileLabel').textContent = 'অডিও ফাইল বাছাই করুন (mp3, wav, m4a, ogg)';
    $('consent').checked = false;
    setStatus(`“${d.name}” কণ্ঠ ক্লোন সম্পন্ন ✓`, 'ok');
  } catch (err) {
    setStatus(err.message || 'ক্লোন ব্যর্থ হয়েছে।', 'error');
  } finally {
    btn.disabled = false;
  }
});

// ---------- history ----------
function addHistory(label, url, ext) {
  state.history.unshift({ label, url, ext });
  state.history = state.history.slice(0, 8);
  const ul = $('history');
  ul.innerHTML = '';
  state.history.forEach((h) => {
    const li = document.createElement('li');
    li.innerHTML = `<span></span><button class="ghost small" type="button">চালান</button><a class="ghost small" href="${h.url}" download="voicez-${Date.now()}.${h.ext}">⬇</a>`;
    li.querySelector('span').textContent = h.label;
    li.querySelector('button').addEventListener('click', () => playUrl(h.url, h.label));
    ul.appendChild(li);
  });
  $('historyWrap').hidden = false;
}
function playUrl(url, title) {
  $('player').src = url;
  $('resultTitle').textContent = title;
  $('download').href = url;
  $('result').hidden = false;
  $('player').play().catch(() => {});
}

// ---------- generate ----------
$('generate').addEventListener('click', async () => {
  const text = $('text').value.trim();
  if (!text) return setStatus('কিছু লেখা লিখুন।', 'error');
  const btn = $('generate');
  btn.disabled = true;
  setStatus('ভয়েস তৈরি হচ্ছে… একটু অপেক্ষা করুন।');
  try {
    let res, ext, label;
    if (state.mode === 'stock') {
      const key = $('geminiKey').value.trim();
      if (key.length < 20) throw new Error('স্টক কণ্ঠের জন্য Google AI Studio key দিন।');
      const v = VOICES.find((x) => x.id === state.voice);
      res = await fetch('/api/tts', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, voice: state.voice, style: $('style').value.trim(), apiKey: key }),
      });
      ext = 'wav'; label = `${v.bn} · ${text.slice(0, 30)}`;
    } else {
      const key = $('elevenKey').value.trim();
      if (key.length < 20) throw new Error('ElevenLabs key দিন।');
      const c = state.clones.find((x) => x.id === state.cloneId);
      if (!c) throw new Error('একটি ক্লোন করা কণ্ঠ বেছে নিন (অথবা আগে একটি ক্লোন করুন)।');
      res = await fetch('/api/eleven', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'speak', apiKey: key, voiceId: c.id, text,
          stability: Number($('stability').value) / 100,
          similarity: Number($('similarity').value) / 100,
          style: Number($('style2').value) / 100,
          boost: $('boost').checked,
        }),
      });
      ext = 'mp3'; label = `${c.name} · ${text.slice(0, 30)}`;
    }
    if (!res.ok) throw new Error(await readError(res));
    const blob = await res.blob();
    state.lastUrl = URL.createObjectURL(blob); // kept alive for history
    playUrl(state.lastUrl, label);
    $('download').download = `voicez.${ext}`;
    addHistory(label, state.lastUrl, ext);
    setStatus('তৈরি হয়েছে ✓', 'ok');
  } catch (err) {
    setStatus(err.message || 'কিছু একটা ভুল হয়েছে।', 'error');
  } finally {
    btn.disabled = false;
  }
});
