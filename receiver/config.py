from __future__ import annotations

import os
import shlex
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path


class ConfigError(RuntimeError):
    pass


def load_env(path: Path) -> dict[str, str]:
    if not path.is_absolute():
        raise ConfigError("Config path must be absolute")
    if path.is_symlink():
        raise ConfigError("Config must not be a symlink")
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except FileNotFoundError as exc:
        raise ConfigError(f"Config does not exist: {path}") from exc
    if os.name != "nt" and mode & 0o077:
        raise ConfigError(f"Config permissions must be 0600, got {mode:04o}")

    values: dict[str, str] = {}
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ConfigError(f"Invalid config line {number}")
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or not key.replace("_", "").isalnum() or not key.upper() == key:
            raise ConfigError(f"Invalid config key on line {number}")
        value = value.strip()
        if value and value[:1] in {"'", '"'}:
            try:
                parsed = shlex.split(value, posix=True)
            except ValueError as exc:
                raise ConfigError(f"Invalid quoting on line {number}") from exc
            if len(parsed) != 1:
                raise ConfigError(f"Invalid quoted value on line {number}")
            value = parsed[0]
        values[key] = value
    return values


def _required(values: dict[str, str], key: str, *, allow_empty: bool = False) -> str:
    value = values.get(key, "")
    if not value and not allow_empty:
        raise ConfigError(f"Required setting is empty: {key}")
    return value


def _path(values: dict[str, str], key: str, *, must_exist: bool = False) -> Path:
    value = Path(_required(values, key)).expanduser()
    if not value.is_absolute():
        raise ConfigError(f"{key} must be an absolute path")
    if value.is_symlink():
        raise ConfigError(f"{key} must not be a symlink")
    if must_exist and not value.exists():
        raise ConfigError(f"{key} does not exist")
    return value


def _integer(
    values: dict[str, str],
    key: str,
    default: int,
    *,
    minimum: int,
    maximum: int,
) -> int:
    raw = values.get(key, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ConfigError(f"{key} must be between {minimum} and {maximum}")
    return value


@dataclass(frozen=True)
class Config:
    config_path: Path
    token: str
    incoming_dir: Path
    outbox_dir: Path
    state_file: Path
    pairing_file: Path
    lock_file: Path
    log_dir: Path
    codex_binary: Path
    default_cwd: Path
    runtime_roots: tuple[Path, ...]
    generated_media_roots: tuple[Path, ...]
    permission_profile: str
    approval_policy: str
    long_poll_timeout: int
    max_inbound_bytes: int
    max_outbound_bytes: int
    approval_timeout: int
    pairing_ttl: int
    max_text_units: int
    pending_turns_max: int
    pending_turn_max_age: int

    @classmethod
    def from_file(cls, path: Path, *, allow_empty_token: bool = False) -> "Config":
        values = load_env(path)
        token = _required(values, "TELEGRAM_BOT_TOKEN", allow_empty=allow_empty_token)
        incoming = _path(values, "TELEGRAM_INCOMING_DIR", must_exist=True)
        outbox = _path(values, "TELEGRAM_OUTBOX_DIR", must_exist=True)
        state_file = _path(values, "TELEGRAM_STATE_FILE")
        pairing_file = _path(values, "TELEGRAM_PAIRING_FILE")
        lock_file = _path(values, "TELEGRAM_LOCK_FILE")
        log_dir = _path(values, "TELEGRAM_LOG_DIR", must_exist=True)
        codex_binary = _path(values, "CODEX_BINARY", must_exist=True)
        default_cwd = _path(values, "CODEX_DEFAULT_CWD", must_exist=True)

        roots_raw = _required(values, "CODEX_RUNTIME_ROOTS")
        roots = tuple(
            Path(item).expanduser() for item in roots_raw.split(os.pathsep) if item
        )
        if not roots or any(not item.is_absolute() for item in roots):
            raise ConfigError("CODEX_RUNTIME_ROOTS must contain absolute paths")
        for root in roots:
            if root.is_symlink() or not root.is_dir():
                raise ConfigError(f"Invalid runtime root: {root}")

        generated_raw = values.get(
            "CODEX_GENERATED_MEDIA_ROOTS",
            str(Path.home() / ".codex/generated_images"),
        )
        generated_roots = tuple(
            Path(item).expanduser()
            for item in generated_raw.split(os.pathsep)
            if item
        )
        if not generated_roots or any(not item.is_absolute() for item in generated_roots):
            raise ConfigError(
                "CODEX_GENERATED_MEDIA_ROOTS must contain absolute paths"
            )
        for root in generated_roots:
            if root.is_symlink():
                raise ConfigError(f"Invalid generated media root: {root}")

        permission_profile = values.get("CODEX_PERMISSION_PROFILE", ":workspace")
        if permission_profile != ":workspace":
            raise ConfigError("Only the :workspace permission profile is supported")
        approval_policy = values.get("CODEX_APPROVAL_POLICY", "on-request")
        if approval_policy not in {"untrusted", "on-request"}:
            raise ConfigError("CODEX_APPROVAL_POLICY must be untrusted or on-request")

        if os.name != "nt":
            for directory in (incoming, outbox, log_dir, default_cwd):
                if stat.S_IMODE(directory.stat().st_mode) & 0o077:
                    raise ConfigError(
                        f"Directory must not be accessible by group/others: {directory}"
                    )

        return cls(
            config_path=path,
            token=token,
            incoming_dir=incoming,
            outbox_dir=outbox,
            state_file=state_file,
            pairing_file=pairing_file,
            lock_file=lock_file,
            log_dir=log_dir,
            codex_binary=codex_binary,
            default_cwd=default_cwd,
            runtime_roots=roots,
            generated_media_roots=generated_roots,
            permission_profile=permission_profile,
            approval_policy=approval_policy,
            long_poll_timeout=_integer(
                values, "TELEGRAM_LONG_POLL_TIMEOUT", 25, minimum=5, maximum=50
            ),
            max_inbound_bytes=_integer(
                values,
                "TELEGRAM_MAX_INBOUND_BYTES",
                20 * 1024 * 1024,
                minimum=1024,
                maximum=20 * 1024 * 1024,
            ),
            max_outbound_bytes=_integer(
                values,
                "TELEGRAM_MAX_OUTBOUND_BYTES",
                25 * 1024 * 1024,
                minimum=1024,
                maximum=50 * 1024 * 1024,
            ),
            approval_timeout=_integer(
                values, "CODEX_APPROVAL_TIMEOUT_SECONDS", 300, minimum=30, maximum=900
            ),
            pairing_ttl=_integer(
                values, "TELEGRAM_PAIRING_TTL_SECONDS", 600, minimum=120, maximum=1800
            ),
            max_text_units=_integer(
                values, "TELEGRAM_MAX_TEXT_UNITS", 3800, minimum=1000, maximum=4000
            ),
            pending_turns_max=_integer(
                values, "TELEGRAM_PENDING_TURNS_MAX", 10, minimum=1, maximum=50
            ),
            pending_turn_max_age=_integer(
                values,
                "TELEGRAM_PENDING_TURN_MAX_AGE_SECONDS",
                7200,
                minimum=300,
                maximum=86400,
            ),
        )


def codex_environment() -> dict[str, str]:
    """Return a child environment that never contains the Telegram credential."""
    blocked_prefixes = ("TELEGRAM_",)
    blocked_exact = {"BOT_TOKEN", "PAIRING_CODE"}
    return {
        key: value
        for key, value in os.environ.items()
        if key not in blocked_exact and not key.startswith(blocked_prefixes)
    }


def codex_command(binary: Path, *args: str) -> list[str]:
    """Build a safe argv for native executables and Windows .cmd/.bat shims."""
    if os.name == "nt" and binary.suffix.lower() in {".cmd", ".bat"}:
        return [
            os.environ.get("COMSPEC", "cmd.exe"),
            "/d",
            "/c",
            "call",
            str(binary),
            *args,
        ]
    if binary.suffix.lower() == ".js":
        node = shutil.which("node")
        candidates = [Path(node)] if node else []
        if os.name != "nt":
            candidates.extend((Path("/opt/homebrew/bin/node"), Path("/usr/local/bin/node")))
        for candidate in candidates:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return [str(candidate), str(binary), *args]
    return [str(binary), *args]
