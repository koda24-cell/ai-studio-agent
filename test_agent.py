import unittest

from agent import PLAN, advance


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.goal = {"profile": "public-fixture"}
        self.state = {"goal": self.goal, "completed": []}
        self.control = {"enabled": True}

    def test_resumes_next_stage(self):
        self.state["completed"].append({"engine": PLAN[0]})
        self.assertEqual(advance(self.state, self.goal, self.control, 1, "run"), PLAN[1])

    def test_disabled_queue(self):
        self.control["enabled"] = False
        self.assertEqual(advance(self.state, self.goal, self.control, 0, None), "stopped")

    def test_duplicate_cursor_rejected(self):
        self.state["completed"].append({"engine": PLAN[0]})
        with self.assertRaises(ValueError):
            advance(self.state, self.goal, self.control, 0, None)


if __name__ == "__main__":
    unittest.main()
