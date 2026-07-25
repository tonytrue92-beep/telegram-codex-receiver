from __future__ import annotations

import hashlib
import json
import os
import secrets
import stat
import time
from pathlib import Path
from typing import Any


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    if path.is_symlink():
        raise RuntimeError(f"Refusing symlink state path: {path}")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(temp, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, separators=(",", ":"))
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass


def read_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return dict(default)
    if path.is_symlink():
        raise RuntimeError(f"Refusing symlink state path: {path}")
    if os.name != "nt":
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            raise RuntimeError(f"State permissions must be 0600: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Invalid state file: {path.name}") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"Invalid state object: {path.name}")
    return value


class StateStore:
    def __init__(self, path: Path):
        self.path = path
        defaults = {
            "version": 2,
            "offset": 0,
            "owner_user_id": None,
            "owner_chat_id": None,
            "bot_username": None,
            "current_thread_id": None,
            "fork_source_thread_id": None,
            "sessions": [],
            "queue": [],
            "active_turn": None,
            "pending_delivery": None,
        }
        self.data = read_json(
            path,
            defaults,
        )
        changed = False
        for key, value in defaults.items():
            if key not in self.data:
                self.data[key] = value
                changed = True
        if self.data.get("version") != 2:
            self.data["version"] = 2
            changed = True
        if not isinstance(self.data.get("queue"), list):
            self.data["queue"] = []
            changed = True
        if self.data.get("active_turn") is not None and not isinstance(
            self.data.get("active_turn"), dict
        ):
            self.data["active_turn"] = None
            changed = True
        if self.data.get("pending_delivery") is not None and not isinstance(
            self.data.get("pending_delivery"), dict
        ):
            self.data["pending_delivery"] = None
            changed = True
        for item in self.data.get("sessions", []):
            if "owned_by_receiver" not in item:
                item["owned_by_receiver"] = False
                changed = True
        current = self.data.get("current_thread_id")
        if current and not self.data.get("fork_source_thread_id"):
            match = next(
                (
                    item
                    for item in self.data.get("sessions", [])
                    if item.get("thread_id") == current
                ),
                None,
            )
            if match is not None and not match.get("owned_by_receiver"):
                self.data["fork_source_thread_id"] = current
                self.data["current_thread_id"] = None
                changed = True
        if changed:
            self.save()

    def save(self) -> None:
        _atomic_json(self.path, self.data)

    @property
    def paired(self) -> bool:
        return isinstance(self.data.get("owner_user_id"), int) and isinstance(
            self.data.get("owner_chat_id"), int
        )

    def is_owner(self, user_id: object, chat_id: object, chat_type: object) -> bool:
        return (
            self.paired
            and chat_type == "private"
            and user_id == self.data["owner_user_id"]
            and chat_id == self.data["owner_chat_id"]
        )

    def set_owner(self, user_id: int, chat_id: int) -> None:
        self.data["owner_user_id"] = user_id
        self.data["owner_chat_id"] = chat_id
        self.save()

    def set_offset(self, offset: int) -> None:
        if offset > int(self.data.get("offset") or 0):
            self.data["offset"] = offset
            self.save()

    def set_bot_username(self, username: str) -> None:
        self.data["bot_username"] = username
        self.save()

    def add_session(self, thread_id: str) -> None:
        sessions = [x for x in self.data.get("sessions", []) if x.get("thread_id") != thread_id]
        sessions.insert(
            0,
            {
                "thread_id": thread_id,
                "created_at": int(time.time()),
                "last_used_at": int(time.time()),
                "owned_by_receiver": True,
            },
        )
        self.data["sessions"] = sessions[:20]
        self.data["current_thread_id"] = thread_id
        self.data["fork_source_thread_id"] = None
        self.save()

    def touch_session(self, thread_id: str) -> None:
        sessions = self.data.get("sessions", [])
        for item in sessions:
            if item.get("thread_id") == thread_id:
                item["last_used_at"] = int(time.time())
                break
        self.data["current_thread_id"] = thread_id
        self.data["fork_source_thread_id"] = None
        self.save()

    def new_session(self) -> None:
        self.data["current_thread_id"] = None
        self.data["fork_source_thread_id"] = None
        self.save()

    def enqueue(
        self,
        text: str,
        local_image: Path | None,
        *,
        max_items: int,
        max_age_seconds: int,
        plan_mode: bool = False,
    ) -> dict[str, Any] | None:
        self.prune_queue()
        queue = self.data["queue"]
        if len(queue) >= max_items:
            return None
        now = int(time.time())
        item = {
            "id": secrets.token_hex(4),
            "text": text,
            "local_image": str(local_image) if local_image is not None else None,
            "created_at": now,
            "expires_at": now + max_age_seconds,
            "plan_mode": bool(plan_mode),
        }
        queue.append(item)
        self.save()
        return dict(item)

    def prune_queue(self, now: int | None = None) -> int:
        cutoff = int(time.time()) if now is None else now
        queue = self.data.get("queue", [])
        kept: list[dict[str, Any]] = []
        for item in queue:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                continue
            try:
                expires_at = int(item.get("expires_at") or 0)
            except (TypeError, ValueError):
                continue
            if expires_at >= cutoff:
                kept.append(item)
        removed = len(queue) - len(kept)
        if removed:
            self.data["queue"] = kept
            self.save()
        return removed

    def pop_queue(self) -> dict[str, Any] | None:
        self.prune_queue()
        queue = self.data.get("queue", [])
        if not queue:
            return None
        item = queue.pop(0)
        self.save()
        return dict(item)

    def remove_queue(self, selector: str) -> bool:
        queue = self.data.get("queue", [])
        index: int | None = None
        if selector.isdigit():
            candidate = int(selector) - 1
            if 0 <= candidate < len(queue):
                index = candidate
        else:
            matches = [
                position
                for position, item in enumerate(queue)
                if str(item.get("id", "")).startswith(selector)
            ]
            if len(matches) == 1:
                index = matches[0]
        if index is None:
            return False
        queue.pop(index)
        self.save()
        return True

    def clear_queue(self) -> int:
        count = len(self.data.get("queue", []))
        if count:
            self.data["queue"] = []
            self.save()
        return count

    def set_active_turn(
        self, *, job_id: str, thread_id: str, turn_id: str, started_at: int
    ) -> None:
        self.data["active_turn"] = {
            "job_id": job_id,
            "thread_id": thread_id,
            "turn_id": turn_id,
            "started_at": started_at,
        }
        self.save()

    def clear_active_turn(self) -> None:
        if self.data.get("active_turn") is not None:
            self.data["active_turn"] = None
            self.save()

    def stage_delivery(
        self,
        *,
        job_id: str,
        thread_id: str,
        turn_id: str,
        result: dict[str, Any],
    ) -> None:
        self.data["active_turn"] = None
        self.data["pending_delivery"] = {
            "job_id": job_id,
            "thread_id": thread_id,
            "turn_id": turn_id,
            "result": result,
            "delivery_started": False,
            "created_at": int(time.time()),
        }
        self.save()

    def mark_delivery_started(self) -> None:
        pending = self.data.get("pending_delivery")
        if isinstance(pending, dict) and not pending.get("delivery_started"):
            pending["delivery_started"] = True
            self.save()

    def clear_delivery(self) -> None:
        if self.data.get("pending_delivery") is not None:
            self.data["pending_delivery"] = None
            self.save()

    def select_session(self, selector: str) -> str | None:
        sessions = self.data.get("sessions", [])
        if selector.isdigit():
            index = int(selector) - 1
            if 0 <= index < len(sessions):
                thread_id = str(sessions[index].get("thread_id"))
                self.touch_session(thread_id)
                return thread_id
        matches = [
            str(item.get("thread_id"))
            for item in sessions
            if str(item.get("thread_id", "")).startswith(selector)
        ]
        if len(matches) == 1:
            self.touch_session(matches[0])
            return matches[0]
        return None

    def select_thread(self, thread_id: str) -> bool:
        owned = any(
            item.get("thread_id") == thread_id and item.get("owned_by_receiver") is True
            for item in self.data.get("sessions", [])
        )
        if owned:
            self.data["current_thread_id"] = thread_id
            self.data["fork_source_thread_id"] = None
        else:
            self.data["current_thread_id"] = None
            self.data["fork_source_thread_id"] = thread_id
        self.save()
        return owned


def generate_pairing(path: Path, ttl_seconds: int) -> str:
    code = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        code.encode("ascii"), salt=salt, n=2**14, r=8, p=1, dklen=32
    )
    value = {
        "version": 1,
        "salt": salt.hex(),
        "digest": digest.hex(),
        "expires_at": int(time.time()) + ttl_seconds,
        "pending": None,
    }
    _atomic_json(path, value)
    return code


def begin_pairing(path: Path, code: str, user_id: int, chat_id: int) -> str | None:
    value = read_json(path, {})
    if not value or int(value.get("expires_at") or 0) < int(time.time()):
        return None
    if value.get("pending") is not None:
        return None
    try:
        salt = bytes.fromhex(str(value["salt"]))
        expected = bytes.fromhex(str(value["digest"]))
    except (KeyError, ValueError):
        return None
    actual = hashlib.scrypt(
        code.encode("ascii", errors="ignore"), salt=salt, n=2**14, r=8, p=1, dklen=32
    )
    if not secrets.compare_digest(expected, actual):
        return None
    nonce = secrets.token_urlsafe(12)
    value["digest"] = None
    value["salt"] = None
    value["pending"] = {
        "user_id": user_id,
        "chat_id": chat_id,
        "nonce_hash": hashlib.sha256(nonce.encode()).hexdigest(),
        "expires_at": min(int(value["expires_at"]), int(time.time()) + 300),
    }
    _atomic_json(path, value)
    return nonce


def confirm_pairing(path: Path, nonce: str, user_id: int, chat_id: int) -> bool:
    value = read_json(path, {})
    pending = value.get("pending") or {}
    actual_hash = hashlib.sha256(nonce.encode()).hexdigest()
    valid = (
        int(pending.get("expires_at") or 0) >= int(time.time())
        and pending.get("user_id") == user_id
        and pending.get("chat_id") == chat_id
        and secrets.compare_digest(str(pending.get("nonce_hash") or ""), actual_hash)
    )
    if valid:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
    return valid
