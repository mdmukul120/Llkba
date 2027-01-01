# -*- coding: utf-8 -*-
"""
মডেল বানানো + Hugging Face-এ আপলোড — শুরু করার জন্য সহজ উদাহরণ।

কাজ: ম্যাচের টাইটেল দেখে খেলার ধরন (ক্রিকেট/ফুটবল/টেনিস...) চেনা শেখানো।
এটা একটা text-classification মডেল — আগের থেকে তৈরি multilingual BERT-কে
আমাদের ছোট ডেটা দিয়ে fine-tune করে, তারপর `mukul00q/Mukul.BD`-তে পাঠায়।

চালানোর নিয়ম (বিস্তারিত: README_BN.md):
    pip install -r requirements.txt
    export HF_TOKEN=hf_তোমার_টোকেন        # Windows: set HF_TOKEN=...
    python train_and_upload.py --push      # --push ছাড়া শুধু লোকালি সেভ হবে

    # অন্য base মডেল ব্যবহার করতে চাইলে:
    python train_and_upload.py --base-model distilbert-base-uncased --push
"""

import argparse
import json
import os
import random
import sys
from pathlib import Path

REPO_ID = "mukul00q/Mukul.BD"  # তোমার Hugging Face মডেল রেপো
DEFAULT_BASE = "distilbert-base-multilingual-cased"  # বাংলা + English দুটোই বোঝে
LABELS = ["cricket", "football", "tennis", "basketball"]  # ক্রমটা সবার জন্য একই রাখতে হবে

# --- ছোট্ট নমুনা ডেটা: (টাইটেল, লেবেল) -------------------------------------
# বাস্তব কাজে এখানে নিজের ডেটা বসাও (যত বেশি ভালো ডেটা, তত ভালো মডেল)।
SAMPLE_DATA = [
    ("Bangladesh vs India cricket match live", "cricket"),
    ("Dhaka Capitals vs Sylhet Strikers T20", "cricket"),
    ("Pakistan vs New Zealand ODI series", "cricket"),
    ("IPL final: Chennai Super Kings vs Mumbai Indians", "cricket"),
    ("BPL: Rangpur Riders beat Fortune Barishal by 5 wickets", "cricket"),
    ("Test match day 3 highlights and scorecard", "cricket"),
    ("Real Madrid vs Barcelona football match", "football"),
    ("Bangladesh football team vs India FIFA qualifier", "football"),
    ("Premier League: Arsenal vs Chelsea live", "football"),
    ("World Cup semifinal: Argentina vs France", "football"),
    ("La Liga match tonight at 2 AM", "football"),
    ("Champions League quarter final live stream", "football"),
    ("Wimbledon tennis final: Alcaraz vs Sinner", "tennis"),
    ("US Open tennis semifinal live", "tennis"),
    ("ATP tennis tournament schedule today", "tennis"),
    ("Roland Garros tennis match highlights", "tennis"),
    ("Davis Cup tennis tie results", "tennis"),
    ("Australian Open women's tennis final", "tennis"),
    ("NBA basketball: Los Angeles Lakers vs Boston Celtics", "basketball"),
    ("NBA playoffs live match tonight", "basketball"),
    ("Chicago Bulls vs Miami Heat basketball game", "basketball"),
    ("EuroLeague basketball match live", "basketball"),
    ("WNBA basketball results and highlights", "basketball"),
    ("FIBA basketball world cup quarter final", "basketball"),
]


def load_extra_data(json_path: Path):
    """থাকলে output/live_matches.json থেকে title+category নিয়ে আসে (scraper-এর আউটপুট)।"""
    extra = []
    if json_path.exists():
        try:
            items = json.loads(json_path.read_text(encoding="utf-8"))
            for it in items:
                title, cat = it.get("title", ""), str(it.get("category", "")).lower()
                for label in LABELS:
                    if label in cat:
                        extra.append((title, label))
        except Exception as exc:  # ভাঙা JSON হলে নমুনা ডেটা দিয়েই চলবে
            print(f"[!] live_matches.json পড়া যায়নি, নমুনা ডেটা ব্যবহার হচ্ছে: {exc}")
    return extra


class TextDataset:
    """সহজ Dataset — আলাদা `datasets` লাইব্রেরি লাগবে না।"""

    def __init__(self, data, tokenizer, label2id, max_len=64):
        self.rows = []
        for text, label in data:
            enc = tokenizer(text, truncation=True, max_length=max_len, padding="max_length")
            self.rows.append({**enc, "labels": label2id[label]})

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return self.rows[i]


def collate(batch):
    """tokenizer-এর আউটপুট (input_ids ইত্যাদি) tensor-এ বদলে দেয়।"""
    import torch

    keys = batch[0].keys()
    return {k: torch.tensor([b[k] for b in batch]) for k in keys}


def main():
    ap = argparse.ArgumentParser(description="মডেল ট্রেইন করে Hugging Face-এ আপলোড")
    ap.add_argument("--base-model", default=DEFAULT_BASE, help="শুরু করার base মডেল")
    ap.add_argument("--output-dir", default="mukul-bd-model", help="লোকাল সেভের ফোল্ডার")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--push", action="store_true", help="ট্রেইনের পর HF-এ আপলোড করবে")
    args = ap.parse_args()

    try:
        import torch
        from torch.utils.data import DataLoader
        from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup
    except ImportError:
        sys.exit("❌ transformers/torch লাগবে। আগে চালাও:  pip install -r requirements.txt")

    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if args.push and not token:
        sys.exit("❌ HF_TOKEN পাওয়া যায়নি। Hugging Face > Settings > Access Tokens থেকে টোকেন বানিয়ে "
                 "পরিবেশে বসাও (কোডে হার্ডকোড কোরো না, কাউকে দিও না)।")

    label2id = {l: i for i, l in enumerate(LABELS)}
    id2label = {i: l for l, i in label2id.items()}

    data = SAMPLE_DATA + load_extra_data(Path(__file__).resolve().parent.parent / "output" / "live_matches.json")
    random.seed(42)
    random.shuffle(data)
    print(f"[+] মোট {len(data)}টি উদাহরণ দিয়ে ট্রেইনিং শুরু... (base: {args.base_model})")

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.base_model,
        num_labels=len(LABELS),
        label2id=label2id,
        id2label=id2label,
    )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    print(f"[+] ডিভাইস: {device}  {'(GPU — ভালো!)' if device == 'cuda' else '(CPU — Colab GPU নিলে অনেক দ্রুত হবে)'}")

    loader = DataLoader(TextDataset(data, tokenizer, label2id), batch_size=8, shuffle=True, collate_fn=collate)
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
    steps = len(loader) * args.epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * steps), steps)

    model.train()
    for epoch in range(args.epochs):
        total = 0.0
        for batch in loader:
            batch = {k: v.to(device) for k, v in batch.items()}
            loss = model(**batch).loss
            loss.backward()
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
            total += loss.item()
        print(f"  epoch {epoch + 1}/{args.epochs}  গড় loss: {total / max(len(loader), 1):.4f}")

    # লোকালি সেভ — এখানে config.json + model.safetensors তৈরি হবে
    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    print(f"[✓] মডেল সেভ হয়েছে: {args.output_dir}/")

    # quick test
    model.eval()
    with torch.no_grad():
        ids = tokenizer("Bangladesh vs India live cricket match", return_tensors="pt", truncation=True).to(device)
        pred = model(**ids).logits.argmax(-1).item()
    print(f"[✓] টেস্ট: 'Bangladesh vs India live cricket match' -> {id2label[pred]}")

    if args.push:
        print(f"[+] {REPO_ID}-এ আপলোড হচ্ছে...")
        model.push_to_hub(REPO_ID, token=token, commit_message="Train sports-title classifier (fine-tuned)")
        tokenizer.push_to_hub(REPO_ID, token=token, commit_message="Train sports-title classifier (fine-tuned)")
        print("[✓] আপলোড শেষ! দেখো: https://huggingface.co/" + REPO_ID)
        print("    এখন README_model_card.md-এর বিষয়বস্তু HF রেপোর README.md-এ বসিয়ে দাও।")
    else:
        print("[i] আপলোড করোনি — করতে চাইলে আবার চালাও:  python train_and_upload.py --push")


if __name__ == "__main__":
    main()
