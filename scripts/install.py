#!/usr/bin/env python3
"""Safe macOS and Windows installer for Telegram Codex Receiver."""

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
TASK_NAME = "TelegramCodexReceiver"
SYSTEM = platform.system()
IS_MACOS = SYSTEM == "Darwin"
IS_WINDOWS = SYSTEM == "Windows"
REPO = Path(__file__).resolve().parents[1]
HOME = Path.home().resolve()

if IS_WINDOWS:
    LOCAL_APP_DATA = Path(
        os.environ.get("LOCALAPPDATA", HOME / "AppData/Local")
    ).resolve()
    APP_DATA = Path(os.environ.get("APPDATA", HOME / "AppData/Roaming")).resolve()
    RUNTIME = LOCAL_APP_DATA / "TelegramCodexReceiver/runtime"
    CONFIG_DIR = APP_DATA / "TelegramCodexReceiver"
    STATE = LOCAL_APP_DATA / "TelegramCodexReceiver/state"
else:
    RUNTIME = HOME / ".local/share/telegram-codex-receiver"
    CONFIG_DIR = HOME / ".config/telegram-codex-receiver"
    STATE = HOME / ".local/state/telegram-codex-receiver"

CONFIG = CONFIG_DIR / "receiver.env"
INCOMING = HOME / "Telegram-Codex-Inbox"
OUTBOX = HOME / "Telegram-Codex-Outbox"
WORKSPACE = HOME / "Codex-Telegram-Workspace"
PLIST = HOME / "Library/LaunchAgents" / f"{LABEL}.plist"


def run(
    command: list[str],
    *,
    check: bool = True,
    cwd: Path | None = None,
    capture: bool = False,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=check,
        text=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        cwd=str(cwd) if cwd else None,
    )


def require_supported_platform() -> None:
    if not (IS_MACOS or IS_WINDOWS):
        raise SystemExit("This installer supports macOS and Windows 10/11.")
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10 or newer is required.")


def windows_account() -> str:
    result = run(["whoami"], capture=True)
    account = result.stdout.strip()
    if not account:
        raise SystemExit("Could not determine the current Windows account.")
    return account


def protect_windows_path(path: Path, *, directory: bool) -> None:
    if not IS_WINDOWS:
        return
    grant = (
        f"{windows_account()}:(OI)(CI)F"
        if directory
        else f"{windows_account()}:F"
    )
    result = run(
        [
            "icacls",
            str(path),
            "/inheritance:r",
            "/grant:r",
            grant,
        ],
        check=False,
        capture=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"Could not apply a private Windows ACL to: {path}")


def private_directory(path: Path) -> None:
    if path.exists() and path.is_symlink():
        raise SystemExit(f"Refusing symlink directory: {path}")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if IS_WINDOWS:
        protect_windows_path(path, directory=True)
    else:
        path.chmod(0o700)


def protect_file(path: Path) -> None:
    if path.is_symlink():
        raise SystemExit(f"Refusing symlink file: {path}")
    if IS_WINDOWS:
        protect_windows_path(path, directory=False)
    else:
        path.chmod(0o600)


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


def venv_python() -> Path:
    if IS_WINDOWS:
        return RUNTIME / "venv/Scripts/python.exe"
    return RUNTIME / "venv/bin/python"


def installer_command(command: str) -> str:
    return subprocess.list2cmdline(
        [sys.executable, str(Path(__file__).resolve()), command]
    )


def render(source: Path, replacements: dict[str, str]) -> str:
    text = source.read_text(encoding="utf-8")
    for key, value in replacements.items():
        text = text.replace(f"__{key}__", value)
    missing = [
        part
        for part in text.split()
        if part.startswith("__") and part.endswith("__")
    ]
    if missing:
        raise SystemExit(f"Unresolved template values: {', '.join(missing)}")
    return text


def prepare() -> None:
    require_supported_platform()
    codex = find_codex()
    for path in (
        RUNTIME,
        CONFIG_DIR,
        STATE,
        STATE / "logs",
        INCOMING,
        OUTBOX,
        WORKSPACE,
    ):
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

    python = venv_python()
    if not python.exists():
        venv.EnvBuilder(with_pip=True, clear=False).create(RUNTIME / "venv")
    run(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            str(RUNTIME / "requirements.lock"),
        ]
    )

    if not CONFIG.exists():
        roots = os.pathsep.join(
            str(path) for path in (WORKSPACE, INCOMING, OUTBOX)
        )
        config_text = render(
            REPO / "templates/receiver.env.example",
            {
                "INCOMING_DIR": str(INCOMING),
                "OUTBOX_DIR": str(OUTBOX),
                "STATE_DIR": str(STATE),
                "CODEX_BINARY": str(codex),
                "WORKSPACE_DIR": str(WORKSPACE),
                "RUNTIME_ROOTS": roots,
                "GENERATED_MEDIA_ROOT": str(
                    HOME / ".codex/generated_images"
                ),
            },
        )
        CONFIG.write_text(config_text, encoding="utf-8")
    protect_file(CONFIG)

    if IS_MACOS:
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
        protect_file(staged)
        run(["plutil", "-lint", str(staged)])

    run(
        [str(python), "-m", "unittest", "discover", "-s", str(REPO / "tests")],
        cwd=REPO,
    )

    print("\nPrepared successfully. No background service was started.")
    print(f"1. Open {CONFIG}")
    print("2. Paste the BotFather token after TELEGRAM_BOT_TOKEN= and save.")
    print(f"3. Run: {installer_command('doctor')}")
    print(f"4. Run: {installer_command('pair')}")
    print(f"5. Run: {installer_command('activate')}")


def token_is_set() -> bool:
    if not CONFIG.is_file() or CONFIG.is_symlink():
        return False
    if not IS_WINDOWS and stat.S_IMODE(CONFIG.stat().st_mode) != 0o600:
        return False
    for line in CONFIG.read_text(encoding="utf-8").splitlines():
        if line.startswith("TELEGRAM_BOT_TOKEN="):
            return bool(line.partition("=")[2].strip().strip("'\""))
    return False


def gateway(*args: str) -> None:
    python = venv_python()
    if not python.is_file():
        launcher = "py -3" if IS_WINDOWS else "python3"
        raise SystemExit(f"Run `{launcher} scripts/install.py prepare` first.")
    run(
        [
            str(python),
            str(RUNTIME / "gateway.py"),
            "--config",
            str(CONFIG),
            *args,
        ]
    )


def doctor() -> None:
    if not token_is_set():
        requirement = "a private ACL" if IS_WINDOWS else "0600 permissions"
        raise SystemExit(
            f"Bot token is missing or config does not have {requirement}: {CONFIG}"
        )
    gateway("--doctor", "--network", "--smoke-codex")


def pair() -> None:
    if not token_is_set():
        raise SystemExit(f"Save the bot token in {CONFIG} first.")
    gateway("--generate-pair-code")
    print("Send `/pair CODE` to the bot, then confirm with the inline button.")


def windows_task_command() -> str:
    return subprocess.list2cmdline(
        [
            str(venv_python()),
            str(RUNTIME / "gateway.py"),
            "--config",
            str(CONFIG),
        ]
    )


def activate() -> None:
    require_supported_platform()
    doctor()
    if IS_WINDOWS:
        run(
            [
                "schtasks",
                "/Create",
                "/TN",
                TASK_NAME,
                "/TR",
                windows_task_command(),
                "/SC",
                "ONLOGON",
                "/RL",
                "LIMITED",
                "/F",
            ]
        )
        run(["schtasks", "/Run", "/TN", TASK_NAME])
        print(f"Receiver started: {TASK_NAME}")
        return

    source = RUNTIME / f"{LABEL}.plist"
    if not source.is_file():
        raise SystemExit("Run prepare first.")
    private_directory(PLIST.parent)
    if PLIST.exists() and PLIST.is_symlink():
        raise SystemExit(f"Refusing symlink plist: {PLIST}")
    shutil.copy2(source, PLIST)
    protect_file(PLIST)
    domain = f"gui/{os.getuid()}"
    run(["launchctl", "bootout", domain, str(PLIST)], check=False)
    run(["launchctl", "bootstrap", domain, str(PLIST)])
    run(["launchctl", "enable", f"{domain}/{LABEL}"])
    print(f"Receiver started: {LABEL}")


def status() -> None:
    require_supported_platform()
    if IS_WINDOWS:
        result = run(
            ["schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST", "/V"],
            check=False,
        )
    else:
        result = run(
            ["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"],
            check=False,
        )
    raise SystemExit(result.returncode)


def deactivate() -> None:
    require_supported_platform()
    if IS_WINDOWS:
        query = run(
            ["schtasks", "/Query", "/TN", TASK_NAME],
            check=False,
            capture=True,
        )
        if query.returncode != 0:
            print("Receiver is not installed in Windows Task Scheduler.")
            return
        run(["schtasks", "/End", "/TN", TASK_NAME], check=False)
        run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"])
        print("Receiver stopped. Files and private configuration were preserved.")
        return

    if not PLIST.exists():
        print("Receiver is not installed as a LaunchAgent.")
        return
    run(
        ["launchctl", "bootout", f"gui/{os.getuid()}", str(PLIST)],
        check=False,
    )
    print("Receiver stopped. Files and private configuration were preserved.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "prepare",
            "doctor",
            "pair",
            "activate",
            "status",
            "deactivate",
        ),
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
