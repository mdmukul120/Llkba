# Hugging Face-এ মডেল কীভাবে বানাবো?

তোমার লিংক: https://huggingface.co/mukul00q/Mukul.BD

> 📱 **মোবাইল ফোন দিয়ে করছো?** তাহলে এই গাইডের বদলে
> [`MOBILE_GUIDE_BN.md`](MOBILE_GUIDE_BN.md) দেখো আর
> [`colab_mobile.ipynb`](colab_mobile.ipynb) নোটবুকটা সরাসরি Colab-এ খোলো —
> PC ছাড়াই হবে, কোড টাইপ করতে হবে না।

## আগে একটা জিনিস সোজা করে নাও

ওই পেজটা এখন **শুধু একটা খালি রেপো (খাতা)** — ভেতরে কোনো মডেল ফাইল নেই,
মডেল কার্ডও নেই ("No model card" লেখা আছে)। রেপো বানানো ≠ মডেল বানানো।

মডেল বানানো মানে ২টা ধাপ:

1. **ট্রেইন করা** — কোড + ডেটা দিয়ে মডেলকে শেখানো (Colab / নিজের PC-তে হয়)
2. **আপলোড করা** — ট্রেইন করা ফাইলগুলো (`model.safetensors`, `config.json`…)
   ওই রেপোতে পাঠিয়ে দেওয়া

ওয়েবসাইটে বসে সরাসরি মডেল বানানো যায় না — ওখানে শুধু রেপো খোলা আর ফাইল রাখা যায়।

## প্রথমে ঠিক করো: কোন ধরনের মডেল?

| তুমি যা চাও | কাজটা | শুরু করার base মডেল |
|---|---|---|
| লেখা/টাইটেল থেকে ধরন চেনা | text-classification | `distilbert-base-multilingual-cased` (বাংলা+English) |
| ছবি বানানো (ব্যানার/আর্ট) | text-to-image | `stable-diffusion` জাতীয় মডেল (বড়, GPU লাগে) |
| বাংলায় চ্যাট করা | text-generation (LLM) | ছোট instruct মডেল fine-tune |
| নিজের ছবি দিয়ে স্টাইল শেখানো | LoRA | Stable Diffusion + LoRA ট্রেইনিং |

শূন্য থেকে (scratch) বড় মডেল বানানো কারো পক্ষে সম্ভব না — সবাই আগের মডেল
নিয়ে নিজের ডেটা দিয়ে **fine-tune** করে। এই গাইডের উদাহরণটাই সেই পদ্ধতি।

> ⚠️ তোমার এই GitHub প্রজেক্টটা (DzriTV scraper + banner generator) একটা **অ্যাপ**,
> ML মডেল না। এটা `Mukul.BD`-তে মডেল হিসেবে চালু হবে না। অ্যাপটা লাইভ দেখাতে
> চাইলে Hugging Face **Spaces**-এ Gradio দিয়ে দেওয়ার নিয়ম আলাদা (শেষে টিপস দেখো)।

## ধাপে ধাপে (এই ফোল্ডারের উদাহরণ দিয়ে)

### ১) টোকেন বানাও (আপলোডের অনুমতি)

1. huggingface.co-তে লগইন → উপরে ডানদিকে প্রোফাইল ছবি → **Settings**
2. বাঁ পাশে **Access Tokens** → **New token** → নাম দাও, ধরন **Write** সিলেক্ট করো
3. টোকেনটা কপি করে রেখো — **কাউকে দিও না, কোডে/চ্যাটে বসিও না।**
   Colab-এ "Secrets" (চাবির আইকন) অথবা পরিবেশ চলক (environment variable)-এ রাখো।

### ২) পরিবেশ তৈরি করো

Colab-এ (সহজ, ফ্রি GPU): নতুন নোটবুক → Runtime → Change runtime type → **T4 GPU**।
তারপর:

```bash
pip install -r requirements.txt
```

নিজের PC-তেও একইভাবে হবে, শুধু CPU-তে ট্রেইনিং ধীর হবে।

### ৩) ট্রেইন করো + আপলোড করো

```bash
export HF_TOKEN=hf_তোমার_টোকেন_এখানে        # Windows CMD হলে: set HF_TOKEN=...
python train_and_upload.py --push
```

`--push` না দিলে মডেল শুধু লোকালি `mukul-bd-model/` ফোল্ডারে সেভ হবে।
ট্রেইন শেষে ফোল্ডারে থাকবে: `config.json`, `model.safetensors`,
tokenizer ফাইল — এগুলোই আসল "মডেল"।

ডেটা বদলাতে চাইলে `train_and_upload.py`-এর ভেতরে `SAMPLE_DATA`-তে নিজের
(টাইটেল, লেবেল) যোগ করো। নতুন লেবেল যোগ করলে `LABELS` তালিকাতেও যোগ করবে।
`output/live_matches.json`-এ আসল ম্যাচ ডেটা থাকলে সেটাও নিজে থেকে নিয়ে নেবে।

### ৪) মডেল কার্ড বসাও

`README_model_card.md` ফাইলটার পুরো বিষয়বস্তু কপি করে HF রেপোর
**README.md**-এ (Files ট্যাব → Add file → Upload) বসিয়ে দাও।
এতে পেজে মডেলের নাম, কাজ আর ব্যবহারের নিয়ম দেখাবে।

### ৫) যাচাই করো

```bash
python test_local.py                 # HF থেকে লোড করে ৪টি টেস্ট চালাবে
python test_local.py ./mukul-bd-model   # লোডাল ফোল্ডার থেকে
```

অথবা অন্য কোথাও থেকে:

```python
from transformers import pipeline
clf = pipeline("text-classification", model="mukul00q/Mukul.BD")
print(clf("Bangladesh vs India live cricket match"))
```

HF পেজের **Files** ট্যাবে `model.safetensors` দেখা গেলেই আপলোড সফল।

## নিজের আসল মডেলের জন্য যা লাগবে

- **ভালো ডেটা** — কয়েকশো/হাজার আসল উদাহরণ (এটাই সবচেয়ে গুরুত্বপূর্ণ অংশ)
- **সঠিক base মডেল** — কাজ অনুযায়ী উপরের টেবিল থেকে বেছে নাও
- **GPU** — বড় মডেলে Colab T4/A100 বা Spaces-এর GPU; CPU-তে দিন লাগতে পারে
- টোকেনের নিরাপত্তা — টোকেন GitHub/HF-এ কখনো পাবলিক কোরো না

## টিপস: তোমার scraper অ্যাপটা দেখাতে চাইলে (Spaces)

Hugging Face-এ **New Space** বানিয়ে `app.py` (Gradio) + `requirements.txt`
দিলে তোমার banner generator-টা ব্রাউজারে লাইভ চালু হবে — সেটা মডেল না, অ্যাপ।
Spaces-এর জন্য আলাদা গাইড লাগলে বোলো, `app.py` বানিয়ে দেব।

## সমস্যা হলে

| সমস্যা | সমাধান |
|---|---|
| `401 Unauthorized` | টোকেন ভুল/মেয়াদ শেষ — নতুন Write টোকেন বানাও |
| `403` | টোকেন Read ধরনের — Write দাও |
| আপলোড হয় কিন্তু Inference কাজ করে না | স্বাভাবিক — সব মডেলে ফ্রি Inference আসে না; `test_local.py` দিয়ে লোড করে দেখো |
| খুব ধীর ট্রেইনিং | Colab-এ GPU অন করো; ছোট base মডেল নাও |
| মডেল পেজে "No model card" | ৪ নম্বর ধাপের README.md বসাও |
