from __future__ import annotations

import json
import mimetypes
import os
import re
from pathlib import Path
from typing import Any, AsyncIterator

import httpx


TOKEN_PATTERN = re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{20,}\b")


class TelegramError(RuntimeError):
    def __init__(self, code: int | None, description: str):
        self.code = code
        safe = TOKEN_PATTERN.sub("[REDACTED]", description)[:300]
        super().__init__(f"Telegram API error {code or 'unknown'}: {safe}")


class TelegramAPI:
    def __init__(self, token: str, long_poll_timeout: int):
        self._token = token
        self._base = f"https://api.telegram.org/bot{token}"
        self._file_base = f"https://api.telegram.org/file/bot{token}"
        self._long_poll_timeout = long_poll_timeout
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=15,
                read=long_poll_timeout + 15,
                write=30,
                pool=30,
            ),
            follow_redirects=False,
            headers={"User-Agent": "telegram-ai-receiver/1.0"},
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def call(self, method: str, data: dict[str, Any] | None = None) -> Any:
        try:
            response = await self._client.post(f"{self._base}/{method}", json=data or {})
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise TelegramError(None, type(exc).__name__) from exc
        if not isinstance(payload, dict) or not payload.get("ok"):
            raise TelegramError(
                payload.get("error_code") if isinstance(payload, dict) else None,
                str(payload.get("description") if isinstance(payload, dict) else "invalid response"),
            )
        return payload.get("result")

    async def get_me(self) -> dict[str, Any]:
        value = await self.call("getMe")
        return value if isinstance(value, dict) else {}

    async def get_webhook_info(self) -> dict[str, Any]:
        value = await self.call("getWebhookInfo")
        return value if isinstance(value, dict) else {}

    async def get_updates(self, offset: int) -> list[dict[str, Any]]:
        value = await self.call(
            "getUpdates",
            {
                "offset": offset,
                "timeout": self._long_poll_timeout,
                "limit": 20,
                "allowed_updates": ["message", "callback_query"],
            },
        )
        return value if isinstance(value, list) else []

    async def send_message(
        self,
        chat_id: int,
        text: str,
        *,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        data: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
        if reply_markup is not None:
            data["reply_markup"] = reply_markup
        value = await self.call("sendMessage", data)
        return value if isinstance(value, dict) else {}

    async def edit_message_text(self, chat_id: int, message_id: int, text: str) -> None:
        await self.call(
            "editMessageText",
            {
                "chat_id": chat_id,
                "message_id": message_id,
                "text": text,
                "disable_web_page_preview": True,
            },
        )

    async def edit_reply_markup(self, chat_id: int, message_id: int) -> None:
        await self.call(
            "editMessageReplyMarkup",
            {"chat_id": chat_id, "message_id": message_id, "reply_markup": {"inline_keyboard": []}},
        )

    async def answer_callback(self, callback_id: str, text: str = "") -> None:
        await self.call(
            "answerCallbackQuery",
            {"callback_query_id": callback_id, "text": text[:180], "show_alert": False},
        )

    async def send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        await self.call("sendChatAction", {"chat_id": chat_id, "action": action})

    async def get_file(self, file_id: str) -> dict[str, Any]:
        value = await self.call("getFile", {"file_id": file_id})
        return value if isinstance(value, dict) else {}

    async def download_file(
        self, remote_path: str, destination: Path, max_bytes: int
    ) -> int:
        if remote_path.startswith("/") or ".." in Path(remote_path).parts:
            raise TelegramError(None, "unsafe remote file path")
        temp = destination.with_suffix(destination.suffix + ".part")
        if temp.exists():
            temp.unlink()
        total = 0
        try:
            async with self._client.stream(
                "GET", f"{self._file_base}/{remote_path}"
            ) as response:
                response.raise_for_status()
                fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    with os.fdopen(fd, "wb") as handle:
                        async for chunk in response.aiter_bytes():
                            total += len(chunk)
                            if total > max_bytes:
                                raise TelegramError(None, "inbound file exceeds configured limit")
                            handle.write(chunk)
                        handle.flush()
                        os.fsync(handle.fileno())
                except Exception:
                    try:
                        temp.unlink()
                    except FileNotFoundError:
                        pass
                    raise
            os.replace(temp, destination)
            if os.name != "nt":
                os.chmod(destination, 0o600)
            return total
        except httpx.HTTPError as exc:
            try:
                temp.unlink()
            except FileNotFoundError:
                pass
            raise TelegramError(None, type(exc).__name__) from exc

    async def send_document(self, chat_id: int, path: Path) -> None:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        try:
            with path.open("rb") as handle:
                response = await self._client.post(
                    f"{self._base}/sendDocument",
                    data={"chat_id": str(chat_id)},
                    files={"document": (path.name, handle, mime)},
                )
            payload = response.json()
        except (OSError, httpx.HTTPError, ValueError) as exc:
            raise TelegramError(None, type(exc).__name__) from exc
        if not isinstance(payload, dict) or not payload.get("ok"):
            raise TelegramError(
                payload.get("error_code") if isinstance(payload, dict) else None,
                str(payload.get("description") if isinstance(payload, dict) else "invalid response"),
            )
