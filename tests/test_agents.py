import os
import tempfile
import unittest

import agents


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "test.db")
        self.graph = agents.build_graph(self.path)

    def test_math_needs_no_approval(self):
        result = agents.start(self.graph, "a", "calculate (2+3)*4")
        self.assertIsNone(result["approval"])
        self.assertIn("= 20", result["log"][-1])

    def test_pause_survives_restart_then_approve(self):
        self.assertIn("Delete record 2", agents.start(self.graph, "b", "delete record 2")["approval"])
        restarted = agents.build_graph(self.path)
        result = agents.resume(restarted, "b", True)
        self.assertIn("Deleted record 2", result["log"][-1])

    def test_reject_then_continue(self):
        agents.start(self.graph, "c", "delete record 1 then calculate 10/4")
        result = agents.resume(self.graph, "c", False)
        self.assertTrue(any("Rejected" in line for line in result["log"]))
        self.assertIn("2.5", result["log"][-1])

    def test_cannot_approve_twice(self):
        agents.start(self.graph, "d", "delete record 1")
        agents.resume(self.graph, "d", True)
        with self.assertRaises(LookupError):
            agents.resume(self.graph, "d", True)
