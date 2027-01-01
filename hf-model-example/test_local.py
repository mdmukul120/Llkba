# -*- coding: utf-8 -*-
"""আপলোডের পর মডেল ঠিকমতো লোড হয় কিনা পরীক্ষা।

চালাও:  python test_local.py            # Hugging Face থেকে mukul00q/Mukul.BD লোড করবে
        python test_local.py ./mukul-bd-model   # লোকাল ফোল্ডার থেকে লোড করবে
"""
import sys

from transformers import pipeline

model_id = sys.argv[1] if len(sys.argv) > 1 else "mukul00q/Mukul.BD"
clf = pipeline("text-classification", model=model_id, device=-1)
for text in [
    "Bangladesh vs India live cricket match",
    "Real Madrid vs Barcelona football match tonight",
    "Wimbledon tennis final live stream",
    "NBA basketball: Lakers vs Celtics",
]:
    print(text, "->", clf(text))
