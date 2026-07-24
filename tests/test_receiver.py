from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from gateway import Receiver, SEND_MARKER, safe_filename, split_telegram_text
from receiver.config import codex_command, codex_environment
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

    def test_send_marker_accepts_windows_absolute_path(self) -> None:
        match = SEND_MARKER.search(
            r"[[TG_SEND_PROPOSAL:C:\Temp\Telegram-Codex-Outbox\demo.png]]"
        )
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(
            match.group(1),
            r"C:\Temp\Telegram-Codex-Outbox\demo.png",
        )


class PairingTests(unittest.TestCase):
    def test_pairing_requires_code_then_one_time_nonce(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pairing.json"
            code = generate_pairing(path, 600)
            if os.name != "nt":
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

    def test_windows_codex_shim_uses_cmd_without_shell(self) -> None:
        binary = Path("C:/Tools/codex.cmd")
        with patch("receiver.config.os.name", "nt"):
            command = codex_command(
                binary,
                "app-server",
                "--listen",
                "stdio://",
            )
        self.assertTrue(command[0].lower().endswith("cmd.exe"))
        self.assertEqual(command[1:3], ["/d", "/c"])
        self.assertEqual(command[3], "call")
        self.assertTrue(command[4].endswith("codex.cmd"))

    @unittest.skipUnless(os.name == "nt", "Windows integration test")
    def test_windows_codex_shim_executes_batch_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            shim = Path(directory) / "codex test.cmd"
            shim.write_bytes(b"@echo off\r\necho codex-shim-ok %1\r\n")
            result = subprocess.run(
                codex_command(shim, "status"),
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout={result.stdout!r} stderr={result.stderr!r}",
        )
        self.assertIn("codex-shim-ok status", result.stdout)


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

    def test_completed_image_generation_is_attached_to_turn_result(self) -> None:
        app = object.__new__(CodexAppServer)
        app.stream_handler = None
        app._items = {}
        app.active_turn_id = None
        app._turn_results = {}
        app._turn_events = {}
        app._handle_notification(
            "item/completed",
            {
                "turnId": "turn-2",
                "item": {
                    "id": "image-1",
                    "type": "imageGeneration",
                    "status": "completed",
                    "savedPath": "/trusted/generated/image.png",
                },
            },
        )
        self.assertEqual(
            app._turn_results["turn-2"]["generated_media"],
            ["/trusted/generated/image.png"],
        )


class GeneratedMediaTests(unittest.TestCase):
    def test_generated_media_is_copied_only_from_trusted_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            generated = root / "generated"
            outbox = root / "outbox"
            outside = root / "outside"
            for path in (generated, outbox, outside):
                path.mkdir(mode=0o700)
            source = generated / "image.png"
            source.write_bytes(b"\x89PNG\r\nsafe-test-image")
            rejected = outside / "image.png"
            rejected.write_bytes(b"\x89PNG\r\noutside")

            receiver = object.__new__(Receiver)
            receiver.config = SimpleNamespace(
                generated_media_roots=(generated,),
                outbox_dir=outbox,
                max_outbound_bytes=1_000_000,
            )

            staged, reason = receiver.stage_generated_media(source)
            self.assertEqual(reason, "ok")
            self.assertIsNotNone(staged)
            assert staged is not None
            self.assertEqual(staged.read_bytes(), source.read_bytes())
            self.assertEqual(staged.parent, outbox)
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(staged.stat().st_mode), 0o600)

            blocked, reason = receiver.stage_generated_media(rejected)
            self.assertIsNone(blocked)
            self.assertIn("вне разрешенной", reason)


class GeneratedMediaDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_valid_generated_media_is_sent_without_confirmation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            generated = root / "generated"
            outbox = root / "outbox"
            generated.mkdir(mode=0o700)
            outbox.mkdir(mode=0o700)
            source = generated / "image.png"
            source.write_bytes(b"\x89PNG\r\nsafe-test-image")

            receiver = object.__new__(Receiver)
            receiver.config = SimpleNamespace(
                generated_media_roots=(generated,),
                outbox_dir=outbox,
                max_outbound_bytes=1_000_000,
            )
            receiver.log = Mock()
            receiver.tg = SimpleNamespace(
                send_document=AsyncMock(),
                send_message=AsyncMock(),
            )

            sent = await receiver.send_generated_media(42, source)

            self.assertTrue(sent)
            receiver.tg.send_document.assert_awaited_once()
            receiver.tg.send_message.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
