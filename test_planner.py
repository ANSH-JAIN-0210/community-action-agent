import io
import unittest
from unittest.mock import MagicMock, patch

from planner import plan, recall


class PlannerTests(unittest.TestCase):
    def test_synonyms(self):
        db = MagicMock()
        db.execute.return_value.fetchall.return_value = [
            {"details": "vacancy", "id": 17, "action": 3}
        ]
        self.assertIn(
            "#17", recall(db, {"area": "Employment", "owner": "test", "details": "job"})
        )

    @patch.dict("os.environ", OPENAI_API_KEY="fake")
    @patch("urllib.request.urlopen")
    def test_planner(self, send):
        case = {
            "area": "Education",
            "details": "practice geometry",
            "use_ai": True,
            "recipient": "approved",
        }
        send.return_value = io.BytesIO(
            b'{"output":[{"content":[{"type":"output_text","text":"Test plan"}]}]}'
        )
        self.assertIn("Test plan", plan(None, case, lambda c: "local"))
        send.side_effect = TimeoutError()
        self.assertIn("local", plan(None, case, lambda c: "local"))
        case["use_ai"] = False
        self.assertEqual(plan(None, case, lambda c: "local"), "local")
        self.assertEqual(send.call_count, 2)
