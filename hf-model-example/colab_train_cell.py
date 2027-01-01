# মোবাইল Colab নোটবুকের ট্রেইনিং সেল — এই কোডটা নোটবুকের ভেতরে থাকে,
# তাই আলাদা ফাইল clone করার দরকার নেই। আগের সেলে HF_TOKEN সেট করা থাকতে হবে।
import os
import random

import torch
from torch.utils.data import DataLoader
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_linear_schedule_with_warmup,
)

REPO_ID = "mukul00q/Mukul.BD"
BASE_MODEL = "distilbert-base-multilingual-cased"  # বাংলা + English বোঝে
LABELS = ["cricket", "football", "tennis", "basketball"]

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

label2id = {label: i for i, label in enumerate(LABELS)}
id2label = {i: label for label, i in label2id.items()}
random.seed(42)
random.shuffle(SAMPLE_DATA)
print(f"মোট {len(SAMPLE_DATA)}টি উদাহরণ দিয়ে ট্রেইনিং শুরু...")

tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
model = AutoModelForSequenceClassification.from_pretrained(
    BASE_MODEL, num_labels=len(LABELS), label2id=label2id, id2label=id2label
)
device = "cuda" if torch.cuda.is_available() else "cpu"
model.to(device)
print("ডিভাইস:", device, "| GPU দেখালে ভালো, CPU দেখালে ধীর হবে")


class TextDataset(torch.utils.data.Dataset):
    def __init__(self, data):
        self.rows = []
        for text, label in data:
            enc = tokenizer(text, truncation=True, max_length=64, padding="max_length")
            self.rows.append({**enc, "labels": label2id[label]})

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return self.rows[i]


def collate(batch):
    return {k: torch.tensor([b[k] for b in batch]) for k in batch[0]}


loader = DataLoader(TextDataset(SAMPLE_DATA), batch_size=8, shuffle=True, collate_fn=collate)
optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
epochs = 3
scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * len(loader) * epochs), len(loader) * epochs)

model.train()
for epoch in range(epochs):
    total = 0.0
    for batch in loader:
        batch = {k: v.to(device) for k, v in batch.items()}
        loss = model(**batch).loss
        loss.backward()
        optimizer.step()
        scheduler.step()
        optimizer.zero_grad()
        total += loss.item()
    print(f"epoch {epoch + 1}/{epochs}  গড় loss: {total / max(len(loader), 1):.4f}")

model.save_pretrained("/content/mukul-bd-model")
tokenizer.save_pretrained("/content/mukul-bd-model")
print("লোকালি সেভ হয়েছে: /content/mukul-bd-model")

token = os.environ.get("HF_TOKEN")
if not token:
    raise RuntimeError("HF_TOKEN পাওয়া যায়নি — আগের সেলটা চালিয়ে টোকেন বসাও।")
model.push_to_hub(REPO_ID, token=token, commit_message="Train sports-title classifier from mobile Colab")
tokenizer.push_to_hub(REPO_ID, token=token, commit_message="Train sports-title classifier from mobile Colab")
print("✅ আপলোড শেষ! দেখো: https://huggingface.co/" + REPO_ID)
