// VoiceZ front-end: pick a voice, send text to /api/tts, play/download the WAV.

const VOICES = [
  { id: 'Achernar', bn: 'শিউলি', g: 'f' },
  { id: 'Vindemiatrix', bn: 'মরিয়ম', g: 'f' },
  { id: 'Despina', bn: 'মায়া', g: 'f' },
  { id: 'Sulafat', bn: 'আনিকা', g: 'f' },
  { id: 'Gacrux', bn: 'অপর্ণা', g: 'f' },
  { id: 'Callirrhoe', bn: 'ঝুমুর', g: 'f' },
  { id: 'Erinome', bn: 'তিথি', g: 'f' },
  { id: 'Kore', bn: 'ফারজানা', g: 'f' },
  { id: 'Aoede', bn: 'বৃষ্টি', g: 'f' },
  { id: 'Pulcherrima', bn: 'নুসরাত', g: 'f' },
  { id: 'Autonoe', bn: 'জোনাকি', g: 'f' },
  { id: 'Leda', bn: 'ঐশী', g: 'f' },
  { id: 'Zephyr', bn: 'চৈতি', g: 'f' },
  { id: 'Laomedeia', bn: 'লাবণ্য', g: 'f' },
  { id: 'Enceladus', bn: 'নিবিড়', g: 'm' },
  { id: 'Algieba', bn: 'আরিয়ান', g: 'm' },
  { id: 'Umbriel', bn: 'শুভ', g: 'm' },
  { id: 'Schedar', bn: 'তানভীর', g: 'm' },
  { id: 'Algenib', bn: 'জাহাঙ্গীর', g: 'm' },
  { id: 'Charon', bn: 'কামাল', g: 'm' },
  { id: 'Rasalgethi', bn: 'ইমরান', g: 'm' },
  { id: 'Sadaltager', bn: 'হাশেম', g: 'm' },
  { id: 'Iapetus', bn: 'রায়হান', g: 'm' },
  { id: 'Achird', bn: 'রাকিব', g: 'm' },
  { id: 'Zubenelgenubi', bn: 'সজীব', g: 'm' },
  { id: 'Orus', bn: 'ফয়সাল', g: 'm' },
  { id: 'Alnilam', bn: 'মাহবুব', g: 'm' },
  { id: 'Sadachbia', bn: 'অয়ন', g: 'm' },
  { id: 'Puck', bn: 'তূর্য', g: 'm' },
  { id: 'Fenrir', bn: 'রাফি', g: 'm' },
];

const $ = (id) => document.getElementById(id);
const els = {
  apiKey: $('apiKey'), toggleKey: $('toggleKey'), forgetKey: $('forgetKey'),
  text: $('text'), count: $('count'), style: $('style'),
  voices: $('voices'), generate: $('generate'), status: $('status'),
  result: $('result'), player: $('player'), download: $('download'),
};

const KEY_STORAGE = 'voicez.apiKey';
let selectedVoice = 'Kore';
let filter = 'all';
let lastUrl = null;

// --- API key (kept only in this browser) ---
els.apiKey.value = localStorage.getItem(KEY_STORAGE) || '';
els.apiKey.addEventListener('change', () => {
  const v = els.apiKey.value.trim();
  if (v) localStorage.setItem(KEY_STORAGE, v);
});
els.toggleKey.addEventListener('click', () => {
  const show = els.apiKey.type === 'password';
  els.apiKey.type = show ? 'text' : 'password';
  els.toggleKey.textContent = show ? 'লুকান' : 'দেখান';
});
els.forgetKey.addEventListener('click', () => {
  localStorage.removeItem(KEY_STORAGE);
  els.apiKey.value = '';
  setStatus('API key মুছে ফেলা হয়েছে।');
});

// --- Character counter ---
const updateCount = () => { els.count.textContent = `${els.text.value.length} / 1500`; };
els.text.addEventListener('input', updateCount);
updateCount();

// --- Voice picker ---
function renderVoices() {
  els.voices.innerHTML = '';
  VOICES.filter((v) => filter === 'all' || v.g === filter).forEach((v) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'voice' + (v.id === selectedVoice ? ' selected' : '');
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', String(v.id === selectedVoice));
    b.dataset.id = v.id;
    b.innerHTML = `<span class="vn">${v.bn}</span><span class="vi">${v.id}</span>`;
    b.addEventListener('click', () => { selectedVoice = v.id; renderVoices(); });
    els.voices.appendChild(b);
  });
}
document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => {
  document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('active', x === t));
  filter = t.dataset.gender;
  renderVoices();
}));
renderVoices();

// --- Generate ---
function setStatus(msg, isError = false) {
  els.status.textContent = msg;
  els.status.classList.toggle('error', isError);
}

els.generate.addEventListener('click', async () => {
  const apiKey = els.apiKey.value.trim();
  const text = els.text.value.trim();
  if (apiKey.length < 20) return setStatus('প্রথমে Google AI Studio API key দিন।', true);
  if (!text) return setStatus('কিছু লেখা লিখুন।', true);

  els.generate.disabled = true;
  setStatus('ভয়েস তৈরি হচ্ছে… একটু অপেক্ষা করুন।');
  try {
    const res = await fetch('/api/tts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, voice: selectedVoice, style: els.style.value.trim(), apiKey }),
    });
    if (!res.ok) {
      let msg = `ত্রুটি (${res.status})`;
      try { msg = (await res.json()).error || msg; } catch { /* ignore */ }
      throw new Error(msg);
    }
    const blob = await res.blob();
    if (lastUrl) URL.revokeObjectURL(lastUrl);
    lastUrl = URL.createObjectURL(blob);
    els.player.src = lastUrl;
    els.download.href = lastUrl;
    els.download.download = `voicez-${selectedVoice.toLowerCase()}.wav`;
    els.result.hidden = false;
    els.player.play().catch(() => {});
    setStatus('তৈরি হয়েছে ✓');
  } catch (err) {
    setStatus(err.message || 'কিছু একটা ভুল হয়েছে।', true);
  } finally {
    els.generate.disabled = false;
  }
});
