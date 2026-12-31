// Vercel Serverless Function: premium voice cloning + speech via ElevenLabs.
// Actions (POST JSON):
//   clone  -> { apiKey, action:'clone', name, mime, audioBase64, consent:true }  => { voice_id, name }
//   speak  -> { apiKey, action:'speak', voiceId, text, stability, similarity, style, boost } => audio/mpeg
//   delete -> { apiKey, action:'delete', voiceId } => { ok:true }
// The API key is forwarded to ElevenLabs and never stored or logged.

const EL = 'https://api.elevenlabs.io/v1';
const MAX_TEXT = 1500;
const MAX_SAMPLE_BYTES = 3 * 1024 * 1024; // keeps the JSON body under Vercel's 4.5 MB limit
const AUDIO_MIME = /^audio\/(mpeg|mp3|wav|x-wav|wave|mp4|x-m4a|m4a|webm|ogg|flac)$/;
const VOICE_ID = /^[A-Za-z0-9]{10,40}$/;

function sendJson(res, status, obj) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(obj));
}

const str = (v, max = 1000) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
const num = (v, def) => {
  const n = Number(v);
  return Number.isFinite(n) ? Math.min(1, Math.max(0, n)) : def;
};

async function errorMessage(r) {
  let d = null;
  try { d = await r.json(); } catch { /* not JSON */ }
  const detail = d?.detail;
  if (typeof detail === 'string') return detail;
  if (detail?.message) return detail.message;
  return d?.message || `ElevenLabs ত্রুটি (${r.status})`;
}

function upstreamStatus(s) {
  return [400, 401, 403, 404, 422, 429].includes(s) ? s : 502;
}

module.exports = async (req, res) => {
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return sendJson(res, 405, { error: 'Method not allowed' });
  }

  let body = req.body;
  if (typeof body === 'string') {
    try { body = JSON.parse(body); } catch { body = null; }
  }
  if (!body || typeof body !== 'object') return sendJson(res, 400, { error: 'JSON বডি পাঠান।' });

  const apiKey = str(body.apiKey, 200);
  if (apiKey.length < 20) return sendJson(res, 401, { error: 'ElevenLabs API key দিন।' });
  const headers = { 'xi-api-key': apiKey };
  const signal = AbortSignal.timeout(90000);

  try {
    // ---------- CLONE ----------
    if (body.action === 'clone') {
      if (body.consent !== true) {
        return sendJson(res, 400, { error: 'ক্লোন করার আগে সম্মতির বক্সে টিক দিন।' });
      }
      const mime = str(body.mime, 60);
      if (!AUDIO_MIME.test(mime)) return sendJson(res, 400, { error: 'শুধু অডিও ফাইল (mp3/wav/m4a/ogg) দিন।' });
      const buf = Buffer.from(str(body.audioBase64, MAX_SAMPLE_BYTES * 2), 'base64');
      if (!buf.length) return sendJson(res, 400, { error: 'নমুনা অডিও পাওয়া যায়নি।' });
      if (buf.length > MAX_SAMPLE_BYTES) return sendJson(res, 400, { error: 'নমুনা অডিও ৩ MB-এর মধ্যে রাখুন।' });

      const name = str(body.name, 60) || 'আমার কণ্ঠ';
      const form = new FormData();
      form.append('name', name);
      form.append('description', 'VoiceZ — user-owned voice');
      form.append('remove_background_noise', 'true');
      form.append('files', new Blob([buf], { type: mime }), 'sample');

      const r = await fetch(`${EL}/voices/add`, { method: 'POST', headers, body: form, signal });
      if (!r.ok) return sendJson(res, upstreamStatus(r.status), { error: await errorMessage(r) });
      const d = await r.json();
      if (!d?.voice_id) return sendJson(res, 502, { error: 'ক্লোন তৈরি হয়নি, আবার চেষ্টা করুন।' });
      return sendJson(res, 200, { voice_id: d.voice_id, name });
    }

    // ---------- SPEAK ----------
    if (body.action === 'speak') {
      const text = str(body.text, MAX_TEXT + 1);
      if (!text) return sendJson(res, 400, { error: 'লেখা খালি রাখা যাবে না।' });
      if (text.length > MAX_TEXT) return sendJson(res, 400, { error: `একবারে সর্বোচ্চ ${MAX_TEXT} অক্ষর।` });
      const voiceId = str(body.voiceId, 40);
      if (!VOICE_ID.test(voiceId)) return sendJson(res, 400, { error: 'অবৈধ ভয়েস আইডি।' });

      const r = await fetch(`${EL}/text-to-speech/${voiceId}?output_format=mp3_44100_128`, {
        method: 'POST',
        headers: { ...headers, 'Content-Type': 'application/json', Accept: 'audio/mpeg' },
        body: JSON.stringify({
          text,
          model_id: 'eleven_multilingual_v2',
          voice_settings: {
            stability: num(body.stability, 0.5),
            similarity_boost: num(body.similarity, 0.75),
            style: num(body.style, 0.0),
            use_speaker_boost: body.boost !== false,
          },
        }),
        signal,
      });
      if (!r.ok) return sendJson(res, upstreamStatus(r.status), { error: await errorMessage(r) });
      const audio = Buffer.from(await r.arrayBuffer());
      res.statusCode = 200;
      res.setHeader('Content-Type', 'audio/mpeg');
      res.setHeader('Content-Length', audio.length);
      res.setHeader('Cache-Control', 'no-store');
      return res.end(audio);
    }

    // ---------- DELETE (remove a cloned voice from the account) ----------
    if (body.action === 'delete') {
      const voiceId = str(body.voiceId, 40);
      if (!VOICE_ID.test(voiceId)) return sendJson(res, 400, { error: 'অবৈধ ভয়েস আইডি।' });
      const r = await fetch(`${EL}/voices/${voiceId}`, { method: 'DELETE', headers, signal });
      if (!r.ok) return sendJson(res, upstreamStatus(r.status), { error: await errorMessage(r) });
      return sendJson(res, 200, { ok: true });
    }

    return sendJson(res, 400, { error: 'অজানা action।' });
  } catch (err) {
    const timeout = err?.name === 'TimeoutError' || err?.name === 'AbortError';
    return sendJson(res, 502, {
      error: timeout ? 'সময় শেষ হয়ে গেছে, আবার চেষ্টা করুন।' : 'ElevenLabs সার্ভিসে সংযোগ করা যায়নি।',
    });
  }
};
