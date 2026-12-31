import hashlib
import itertools
import math
import re
import secrets

VERSION = "context-1"
DIM = 512


def features(amount, details):
    tokens = re.findall(r"[^\W\d_]{3,}", details.casefold())[:100]
    terms = set(tokens + [a + " " + b for a, b in itertools.pairwise(tokens)])
    scale = 1 / math.sqrt(max(1, len(terms)))
    values = {0: 1.0, 1: math.log1p(amount) / 10}
    for term in sorted(terms):
        digest = hashlib.blake2s(term.encode(), digest_size=4).digest()
        index = 2 + int.from_bytes(digest, "big") % (DIM - 2)
        values[index] = scale
    return values


def predict(weights, context):
    score = sum(weights[i] * x for i, x in context.items() if i < len(weights))
    return 1 / (1 + math.exp(-max(-35, min(35, score))))


def update(weights, context, success):
    result = list(weights) + [0.0] * (DIM - len(weights))
    error = int(success) - predict(weights, context)
    for index, value in context.items():
        result[index] += 0.25 * error * value
    return result


def choose(rows, context, rng=None):
    rng = rng or secrets.SystemRandom()
    best = max(rows, key=lambda row: predict(row["weights"], context))
    selected = rng.choice(rows) if rng.random() < 0.2 else best
    probability = 0.2 / len(rows) + (0.8 if selected == best else 0)
    return selected, predict(selected["weights"], context), probability


def learn(db, case, success):
    key = (case["area"], case["action"])
    model = db.execute(
        "SELECT weights FROM model WHERE area=%s AND action=%s FOR UPDATE", key
    ).fetchone()
    weights = update(
        model["weights"], features(case["amount"], case["details"]), success
    )
    db.execute(
        """UPDATE model SET weights=%s,samples=samples+1,
       evaluated=evaluated+%s, squared_error=squared_error+%s WHERE area=%s AND action=%s""",
        (
            weights,
            int(case["prediction"] is not None),
            (case["prediction"] - int(success)) ** 2
            if case["prediction"] is not None
            else 0,
            *key,
        ),
    )
