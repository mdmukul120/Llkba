---
library_name: transformers
pipeline_tag: text-classification
base_model: distilbert-base-multilingual-cased
language:
  - bn
  - en
license: apache-2.0
---

# Mukul.BD — Sports Title Classifier

ম্যাচের টাইটেল থেকে খেলার ধরন চেনা (cricket / football / tennis / basketball)।

শুরু করার base মডেল: `distilbert-base-multilingual-cased` (বাংলা + English বোঝে)
— ছোট্ট নমুনা ডেটা দিয়ে fine-tune করা হয়েছে।

## ব্যবহার

```python
from transformers import pipeline

clf = pipeline("text-classification", model="mukul00q/Mukul.BD")
print(clf("Bangladesh vs India live cricket match"))
# [{'label': 'cricket', 'score': 0.98}]
```

## ট্রেইনিং

```bash
pip install -r requirements.txt
python train_and_upload.py --push
```

ডেটা বাড়ালে / বদলালে `train_and_upload.py`-এর `SAMPLE_DATA`-তে নিজের উদাহরণ
(টাইটেল, লেবেল) যোগ করলেই হবে। লেবেল যোগ করলে `LABELS` তালিকাতেও যোগ করতে হবে।

## সীমাবদ্ধতা

এটা শেখার জন্য বানানো ছোট্ট উদাহরণ — নমুনা ডেটা কম, তাই ভুল হতেই পারে।
বাস্তব কাজে হাজার হাজার আসল উদাহরণ দিয়ে ট্রেইন করা দরকার।
