from __future__ import annotations

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gateway import safe_filename, split_telegram_text
from receiver.config import codex_environment
from receiver.codex_app import CodexAppServer
from receiver.state import begin_pairing, confirm_pairing, generate_pairing


class TextTests(unittest.TestCase):
    def test_unicode_split_preserves_every_character(self) -> None:
        original = ("Привет 👋🏽\n" * 1000) + "конец"
        chunks = split_telegram_text(original, 1000)
        self.assertEqual("".join(chunks), original)
        for chunk in chunks:
            units = len(chunk.encode("utf-16-le")) // 2
            self.assertLessEqual(units, 1000)

    def test_filename_blocks_traversal_and_controls(self) -> None:
        value = safe_filename("../../\x00secret.env", "file.bin")
        self.assertNotIn("/", value)
        self.assertNotIn("\\", value)
        self.assertNotIn("\x00", value)
        self.assertFalse(value.startswith("."))


class PairingTests(unittest.TestCase):
    def test_pairing_requires_code_then_one_time_nonce(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pairing.json"
            code = generate_pairing(path, 600)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertIsNone(begin_pairing(path, "000000", 10, 10))
            nonce = begin_pairing(path, code, 10, 10)
            self.assertIsNotNone(nonce)
            self.assertIsNone(begin_pairing(path, code, 10, 10))
            self.assertFalse(confirm_pairing(path, str(nonce), 11, 11))
            self.assertTrue(confirm_pairing(path, str(nonce), 10, 10))
            self.assertFalse(path.exists())


class EnvironmentTests(unittest.TestCase):
    def test_codex_child_never_receives_telegram_token(self) -> None:
        with patch.dict(
            os.environ,
            {
                "TELEGRAM_BOT_TOKEN": "must-not-pass",
                "TELEGRAM_OTHER": "must-not-pass",
                "PATH": "/bin",
            },
            clear=True,
        ):
            child = codex_environment()
        self.assertEqual(child, {"PATH": "/bin"})


class StreamingTests(unittest.TestCase):
    def test_agent_message_delta_is_forwarded(self) -> None:
        received: list[tuple[str, str]] = []
        app = object.__new__(CodexAppServer)
        app.stream_handler = lambda turn_id, delta: received.append((turn_id, delta))
        app._items = {}
        app.active_turn_id = None
        app._turn_results = {}
        app._turn_events = {}
        app._handle_notification(
            "item/agentMessage/delta",
            {"turnId": "turn-1", "itemId": "item-1", "delta": "Привет"},
        )
        self.assertEqual(received, [("turn-1", "Привет")])


if __name__ == "__main__":
    unittest.main()
