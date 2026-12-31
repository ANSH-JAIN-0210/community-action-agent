import random
import unittest

from learning import choose, features, predict, update


class LearningTest(unittest.TestCase):
    def test_context(self):
        rng = random.Random(91)
        rows = [{"action": a, "weights": [0, 0]} for a in (2, 3)]

        def sample(i):
            topic = rng.choice(["visual diagrams", "verbal recall"])
            return features(
                rng.randrange(101),
                f"{topic} lesson {chr(97 + i // 676)}{chr(97 + i // 26 % 26)}{chr(97 + i % 26)}",
            ), 2 if topic == "visual diagrams" else 3

        for i in range(3000):
            x, goal = sample(i)
            selected, _, _ = choose(rows, x, rng)
            reward = (selected["action"] == goal) == (rng.random() < 0.8)
            selected["weights"] = update(selected["weights"], x, reward)
        correct = baseline = 0
        for i in range(3000, 4000):
            x, goal = sample(i)
            best = max(rows, key=lambda r: predict(r["weights"], x))
            correct += best["action"] == goal
            baseline += goal == 2
        print(
            "Synthetic held-out draws, learned vs fixed:", correct, baseline, "/ 1000"
        )
        self.assertGreater(correct, baseline + 250)
