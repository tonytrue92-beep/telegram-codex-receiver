#!/usr/bin/env python3
"""Safe macOS installer for Telegram Codex Receiver."""

from __future__ import annotations

import argparse
import html
import os
import platform
import shutil
import stat
import subprocess
import sys
import venv
from pathlib import Path


LABEL = "io.github.antonpolakov.telegram-codex-receiver"
REPO = Path(__file__).resolve().parents[1]
HOME = Path.home().resolve()
RUNTIME = HOME / ".local/share/telegram-codex-receiver"
CONFIG_DIR = HOME / ".config/telegram-codex-receiver"
CONFIG = CONFIG_DIR / "receiver.env"
STATE = HOME / ".local/state/telegram-codex-receiver"
INCOMING = HOME / "Telegram-Codex-Inbox"
OUTBOX = HOME / "Telegram-Codex-Outbox"
WORKSPACE = HOME / "Codex-Telegram-Workspace"
PLIST = HOME / "Library/LaunchAgents" / f"{LABEL}.plist"


def run(
    command: list[str],
    *,
    check: bool = True,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=check,
        text=True,
        stdin=subprocess.DEVNULL,
        stdout=None,
        stderr=None,
        cwd=str(cwd) if cwd else None,
    )


def require_macos() -> None:
    if platform.system() != "Darwin":
        raise SystemExit("This installer currently supports macOS only.")
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10 or newer is required.")


def private_directory(path: Path) -> None:
    if path.exists() and path.is_symlink():
        raise SystemExit(f"Refusing symlink directory: {path}")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)


def find_codex() -> Path:
    value = shutil.which("codex")
    if not value:
        raise SystemExit(
            "Codex CLI was not found in PATH. Install Codex and run `codex login` first."
        )
    path = Path(value).resolve()
    if not path.is_file():
        raise SystemExit(f"Codex executable is invalid: {path}")
    return path


def render(source: Path, replacements: dict[str, str]) -> str:
    text = source.read_text(encoding="utf-8")
    for key, value in replacements.items():
        text = text.replace(f"__{key}__", value)
    missing = [part for part in text.split() if part.startswith("__") and part.endswith("__")]
    if missing:
        raise SystemExit(f"Unresolved template values: {', '.join(missing)}")
    return text


def prepare() -> None:
    require_macos()
    codex = find_codex()
    for path in (RUNTIME, CONFIG_DIR, STATE, STATE / "logs", INCOMING, OUTBOX, WORKSPACE):
        private_directory(path)

    source_files = {
        REPO / "gateway.py": RUNTIME / "gateway.py",
        REPO / "requirements.lock": RUNTIME / "requirements.lock",
        REPO / "VERSION": RUNTIME / "VERSION",
    }
    for source, target in source_files.items():
        shutil.copy2(source, target)
    receiver_target = RUNTIME / "receiver"
    if receiver_target.exists() and receiver_target.is_symlink():
        raise SystemExit(f"Refusing symlink directory: {receiver_target}")
    shutil.copytree(REPO / "receiver", receiver_target, dirs_exist_ok=True)

    python = RUNTIME / "venv/bin/python"
    if not python.exists():
        venv.EnvBuilder(with_pip=True, clear=False).create(RUNTIME / "venv")
    run([str(python), "-m", "pip", "install", "--disable-pip-version-check", "-r",
         str(RUNTIME / "requirements.lock")])

    if not CONFIG.exists():
        roots = ":".join(str(path) for path in (WORKSPACE, INCOMING, OUTBOX))
        config_text = render(
            REPO / "templates/receiver.env.example",
            {
                "INCOMING_DIR": str(INCOMING),
                "OUTBOX_DIR": str(OUTBOX),
                "STATE_DIR": str(STATE),
                "CODEX_BINARY": str(codex),
                "WORKSPACE_DIR": str(WORKSPACE),
                "RUNTIME_ROOTS": roots,
                "GENERATED_MEDIA_ROOT": str(HOME / ".codex/generated_images"),
            },
        )
        CONFIG.write_text(config_text, encoding="utf-8")
    CONFIG.chmod(0o600)

    plist_text = render(
        REPO / "templates/launchd.plist.template",
        {
            "PYTHON": html.escape(str(python)),
            "GATEWAY": html.escape(str(RUNTIME / "gateway.py")),
            "CONFIG": html.escape(str(CONFIG)),
            "RUNTIME_DIR": html.escape(str(RUNTIME)),
            "STATE_DIR": html.escape(str(STATE)),
        },
    )
    staged = RUNTIME / f"{LABEL}.plist"
    staged.write_text(plist_text, encoding="utf-8")
    staged.chmod(0o600)
    run(["plutil", "-lint", str(staged)])
    run(
        [str(python), "-m", "unittest", "discover", "-s", str(REPO / "tests")],
        cwd=REPO,
    )

    print("\nPrepared successfully. No background service was started.")
    print(f"1. Open {CONFIG}")
    print("2. Paste the BotFather token after TELEGRAM_BOT_TOKEN= and save.")
    print(f"3. Run: {sys.executable} {Path(__file__).resolve()} doctor")
    print(f"4. Run: {sys.executable} {Path(__file__).resolve()} pair")
    print(f"5. Run: {sys.executable} {Path(__file__).resolve()} activate")


def token_is_set() -> bool:
    if not CONFIG.is_file() or CONFIG.is_symlink():
        return False
    if stat.S_IMODE(CONFIG.stat().st_mode) != 0o600:
        return False
    for line in CONFIG.read_text(encoding="utf-8").splitlines():
        if line.startswith("TELEGRAM_BOT_TOKEN="):
            return bool(line.partition("=")[2].strip().strip("'\""))
    return False


def gateway(*args: str) -> None:
    python = RUNTIME / "venv/bin/python"
    if not python.is_file():
        raise SystemExit("Run `python3 scripts/install.py prepare` first.")
    run([str(python), str(RUNTIME / "gateway.py"), "--config", str(CONFIG), *args])


def doctor() -> None:
    if not token_is_set():
        raise SystemExit(
            f"Bot token is missing or config permissions are not 0600: {CONFIG}"
        )
    gateway("--doctor", "--network", "--smoke-codex")


def pair() -> None:
    if not token_is_set():
        raise SystemExit(f"Save the bot token in {CONFIG} first.")
    gateway("--generate-pair-code")
    print("Send `/pair CODE` to the bot, then confirm with the inline button.")


def activate() -> None:
    doctor()
    source = RUNTIME / f"{LABEL}.plist"
    if not source.is_file():
        raise SystemExit("Run prepare first.")
    private_directory(PLIST.parent)
    if PLIST.exists() and PLIST.is_symlink():
        raise SystemExit(f"Refusing symlink plist: {PLIST}")
    shutil.copy2(source, PLIST)
    PLIST.chmod(0o600)
    domain = f"gui/{os.getuid()}"
    run(["launchctl", "bootout", domain, str(PLIST)], check=False)
    run(["launchctl", "bootstrap", domain, str(PLIST)])
    run(["launchctl", "enable", f"{domain}/{LABEL}"])
    print(f"Receiver started: {LABEL}")


def status() -> None:
    result = subprocess.run(
        ["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"],
        check=False,
        text=True,
        stdin=subprocess.DEVNULL,
    )
    raise SystemExit(result.returncode)


def deactivate() -> None:
    if not PLIST.exists():
        print("Receiver is not installed as a LaunchAgent.")
        return
    run(["launchctl", "bootout", f"gui/{os.getuid()}", str(PLIST)], check=False)
    print("Receiver stopped. Files and private configuration were preserved.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("prepare", "doctor", "pair", "activate", "status", "deactivate"),
    )
    args = parser.parse_args()
    {
        "prepare": prepare,
        "doctor": doctor,
        "pair": pair,
        "activate": activate,
        "status": status,
        "deactivate": deactivate,
    }[args.command]()


if __name__ == "__main__":
    main()
