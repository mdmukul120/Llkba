// Vercel Serverless Function: Bengali text -> speech via Gemini TTS.
// The caller supplies their own Google AI Studio API key on every request.
// The key is forwarded to Google and is never stored or logged here.

const MODEL = process.env.GEMINI_TTS_MODEL || 'gemini-2.5-flash-preview-tts';
const MAX_CHARS = 1500;

const VOICES = new Set([
  'Achernar', 'Vindemiatrix', 'Despina', 'Sulafat', 'Gacrux', 'Callirrhoe',
  'Erinome', 'Kore', 'Aoede', 'Pulcherrima', 'Autonoe', 'Leda', 'Zephyr',
  'Laomedeia', 'Enceladus', 'Algieba', 'Umbriel', 'Schedar', 'Algenib',
  'Charon', 'Rasalgethi', 'Sadaltager', 'Iapetus', 'Achird', 'Zubenelgenubi',
  'Orus', 'Alnilam', 'Sadachbia', 'Puck', 'Fenrir',
]);

// Gemini returns raw 16-bit little-endian mono PCM at 24 kHz. Wrap it in a WAV header.
function pcmToWav(pcm, sampleRate = 24000, channels = 1, bitsPerSample = 16) {
  const byteRate = (sampleRate * channels * bitsPerSample) / 8;
  const blockAlign = (channels * bitsPerSample) / 8;
  const header = Buffer.alloc(44);
  header.write('RIFF', 0);
  header.writeUInt32LE(36 + pcm.length, 4);
  header.write('WAVE', 8);
  header.write('fmt ', 12);
  header.writeUInt32LE(16, 16);
  header.writeUInt16LE(1, 20); // PCM
  header.writeUInt16LE(channels, 22);
  header.writeUInt32LE(sampleRate, 24);
  header.writeUInt32LE(byteRate, 28);
  header.writeUInt16LE(blockAlign, 32);
  header.writeUInt16LE(bitsPerSample, 34);
  header.write('data', 36);
  header.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([header, pcm]);
}

function sendJson(res, status, obj) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(obj));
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
  if (!body || typeof body !== 'object') {
    return sendJson(res, 400, { error: 'JSON বডি পাঠান।' });
  }

  const text = typeof body.text === 'string' ? body.text.trim() : '';
  const voice = typeof body.voice === 'string' ? body.voice : 'Kore';
  const style = typeof body.style === 'string' ? body.style.trim().slice(0, 200) : '';
  const apiKey = typeof body.apiKey === 'string' ? body.apiKey.trim() : '';

  if (!text) return sendJson(res, 400, { error: 'লেখা খালি রাখা যাবে না।' });
  if (text.length > MAX_CHARS) {
    return sendJson(res, 400, { error: `একবারে সর্বোচ্চ ${MAX_CHARS} অক্ষর।` });
  }
  if (!VOICES.has(voice)) return sendJson(res, 400, { error: 'অবৈধ কণ্ঠ নির্বাচন।' });
  if (apiKey.length < 20) {
    return sendJson(res, 401, { error: 'Google AI Studio API key দিন।' });
  }

  const prompt = style ? `${style}: ${text}` : text;

  let upstream;
  try {
    upstream = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${MODEL}:generateContent`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-goog-api-key': apiKey,
        },
        body: JSON.stringify({
          contents: [{ parts: [{ text: prompt }] }],
          generationConfig: {
            responseModalities: ['AUDIO'],
            speechConfig: {
              voiceConfig: { prebuiltVoiceConfig: { voiceName: voice } },
            },
          },
        }),
        signal: AbortSignal.timeout(60000),
      },
    );
  } catch (err) {
    return sendJson(res, 502, { error: 'Google TTS সার্ভিসে সংযোগ করা যায়নি।' });
  }

  let data = null;
  try { data = await upstream.json(); } catch { /* non-JSON error page */ }

  if (!upstream.ok) {
    const msg = data?.error?.message || `Google TTS ত্রুটি (${upstream.status})`;
    const status = upstream.status === 400 || upstream.status === 403 || upstream.status === 429
      ? upstream.status
      : 502;
    return sendJson(res, status, { error: msg });
  }

  const part = data?.candidates?.[0]?.content?.parts?.find((p) => p.inlineData?.data);
  if (!part) {
    return sendJson(res, 502, { error: 'কোনো অডিও তৈরি হয়নি। লেখা বদলে আবার চেষ্টা করুন।' });
  }

  const pcm = Buffer.from(part.inlineData.data, 'base64');
  const wav = pcmToWav(pcm);

  res.statusCode = 200;
  res.setHeader('Content-Type', 'audio/wav');
  res.setHeader('Content-Length', wav.length);
  res.setHeader('Cache-Control', 'no-store');
  res.end(wav);
};

module.exports.pcmToWav = pcmToWav;
