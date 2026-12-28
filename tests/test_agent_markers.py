"""`marmalade start` asks nothing when an agent marks its shell, and still asks a person whose terminal only says which
editor it is in."""
try:
    import tidy  # noqa: F401  (the run's temporary folders are removed when it ends)
except ImportError:
    from tests import tidy  # noqa: F401
import os
import unittest
from unittest import mock

from marmalade import cli

try:
    import test_start
except ImportError:
    from tests import test_start


class Sentence(unittest.TestCase):
    setUp = test_start.Start.setUp                      # a made-up site and no network, as the tests of `start` have it

    def test_start_names_the_variable_that_stopped_it_asking(self):
        os.environ["CURSOR_AGENT"] = "1"
        with mock.patch.object(cli.sys, "stdin", mock.Mock(isatty=lambda: True)):
            out = test_start.run("start", "acmedesk.example")[1]
        self.assertIn("This shell looks like an agent's or CI's (CURSOR_AGENT is set), so nothing is asked", out)


class Markers(unittest.TestCase):
    def asks(self, **env):
        """Would a person at a terminal with exactly these variables be asked?"""
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(cli.sys, "stdin", mock.Mock(isatty=lambda: True)):
            return cli._interactive(mock.Mock(no_input=False))

    def test_each_variable_an_agent_sets_stops_the_questions(self):
        for name in ("CLAUDECODE", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED", "CODEX_CI", "CODEX_THREAD_ID", "GEMINI_CLI",
                     "CURSOR_AGENT", "COPILOT_CLI", "OPENCODE", "AI_AGENT", "CI", "MARMALADE_NO_INPUT"):
            with self.subTest(name=name):
                self.assertFalse(self.asks(**{name: "1"}))

    def test_what_a_persons_own_terminal_carries_does_not_count(self):
        self.assertTrue(self.asks())
        for name in ("CURSOR_TRACE_ID", "TERM_PROGRAM", "COPILOT_MODEL", "COPILOT_GITHUB_TOKEN", "OPENCODE_CLIENT", "CODEX_HOME"):
            with self.subTest(name=name):
                self.assertTrue(self.asks(**{name: "1"}))

    def test_the_mark_that_stopped_the_questions_can_be_named(self):
        with mock.patch.dict(os.environ, {"CURSOR_AGENT": "1"}, clear=True):
            self.assertEqual(cli._agent_mark(), "CURSOR_AGENT")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(cli._agent_mark())

    def test_opencodes_own_terminal_is_a_persons(self):
        self.assertTrue(self.asks(OPENCODE="1", OPENCODE_TERMINAL="1"))
        self.assertFalse(self.asks(OPENCODE="1", OPENCODE_TERMINAL="1", CI="1"))      # another mark still counts


if __name__ == "__main__":
    unittest.main()
