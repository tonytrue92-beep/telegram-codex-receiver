# Changelog

## 1.2.1 — 2026-07-25

- Launch JavaScript-based Codex CLI installations through a detected Node.js
  executable, including Homebrew paths on macOS. This keeps Codex App Server
  available when the receiver runs under launchd's minimal environment.

## 1.2.0 — 2026-07-25

- Persist up to 10 pending Telegram tasks and run them in FIFO order.
- Add `/queue`, item cancellation, queue clearing and configurable expiration.
- Journal every started Codex turn and completed result with atomic private state.
- Recover completed turns through `thread/read` after an App Server restart.
- Avoid automatic duplicate delivery when a restart makes Telegram delivery uncertain.
- Add `/recover check|resend|discard` for explicit recovery control.
- Render native Codex `request_user_input` questions as Telegram buttons.
- Stream structured Codex plan updates and add the guarded `/plan` workflow.
- Expand reliability tests from 11 to 17 cases.

## 1.1.0 — 2026-07-24

- Add native Windows 10/11 installation through PowerShell.
- Run the receiver at sign-in through a current-user Task Scheduler task.
- Protect Windows config and runtime data with current-user-only ACLs.
- Support Windows process locking, drive-letter paths, signals and Codex `.cmd`
  launchers.
- Test Python 3.11 and 3.13 on both macOS and Windows in GitHub Actions.

## 1.0.1 — 2026-07-24

- Detect completed Codex App Server `imageGeneration` items.
- Accept generated media only from explicitly trusted local roots.
- Safely stage generated images in the private outbox.
- Automatically send each validated generated media file to the Telegram owner.
- Skip the empty-response placeholder when a turn produced media.

## 1.0.0 — 2026-07-24

- Owner-only Telegram pairing with one-use expiring code.
- Codex App Server integration with persistent and global sessions.
- Safe fork of Desktop/CLI sessions for Telegram work.
- Telegram approval buttons and double confirmation for destructive actions.
- Text, photo and document input with size and path controls.
- Confirmed outbox delivery with secret scanning.
- Streaming answer preview and typing indicator.
- Safe macOS installer, diagnostics and launchd service.
- Release audit, tests, security documentation and Codex installation prompt.
