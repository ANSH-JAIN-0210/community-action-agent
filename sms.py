"""Hashed Bernoulli-style evidence for SMS triage. See README for attribution."""

import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path

MODEL = Path(__file__).with_name("sms.json")


def terms(text):
    words = re.findall(r"[a-z]+|[0-9]+", text.lower())
    return {hashlib.blake2s(w.encode(), digest_size=3).hexdigest() for w in words}


@lru_cache
def load():
    return json.loads(MODEL.read_text())


def flagged(text, model=None):
    model = model or load()
    return model["bias"] + sum(model["weights"].get(t, 0) for t in terms(text)) > 0


def train(rows):
    from collections import Counter

    counts = [Counter(), Counter()]
    sizes = [0, 0]
    for text, label in rows:
        sizes[label] += 1
        counts[label].update(terms(text))
    weights = {}
    for term, n in (counts[0] + counts[1]).items():
        if n >= 3:
            weights[term] = round(
                math.log((counts[1][term] + 0.15) / (sizes[1] + 1))
                - math.log((counts[0][term] + 1) / (sizes[0] + 1)),
                4,
            )
    return {"bias": math.log(sizes[1] / sizes[0]), "weights": weights}


if __name__ == "__main__":
    import random
    import sys
    import zipfile

    with zipfile.ZipFile(sys.argv[1]) as archive:
        lines = archive.read("SMSSpamCollection").decode().splitlines()
    rows = {}
    for line in lines:
        label, text = line.split("\t", 1)
        rows[" ".join(text.lower().split())] = int(label == "spam")
    samples = sorted(rows.items())
    random.Random(957).shuffle(samples)
    split = len(samples) * 4 // 5
    model = train(samples[:split])
    MODEL.write_text(json.dumps(model, sort_keys=True))
    from collections import Counter

    print(
        split,
        len(samples) - split,
        Counter((y, int(flagged(x, model))) for x, y in samples[split:]),
    )
