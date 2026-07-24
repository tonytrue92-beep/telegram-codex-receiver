# Instructions for coding agents

This repository installs a privileged local Telegram-to-Codex gateway.

- Read `SECURITY.md` and `docs/installation.md` before changing or installing it.
- Never ask the user to paste a bot token into chat.
- Never read, print, copy, or commit the real `receiver.env`.
- Do not inspect Codex authentication files, Keychain data, state, logs, or sessions.
- Do not use `sudo`.
- Keep Codex permissions at `:workspace` and approvals at `on-request`.
- Run `python3 -m unittest discover -s tests -v`.
- Run `python3 scripts/audit_release.py` before any commit or publication.
- Installation is staged: `prepare`, private token edit, `doctor`, `pair`, `activate`.
- Stop and let the user complete the private token edit locally.
