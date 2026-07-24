# Security policy

This receiver connects a Telegram bot to a locally authenticated Codex
installation. Treat it as a privileged local automation service.

## Security model

- Only one Telegram user and one private chat can be paired.
- Pairing uses an expiring one-use code plus an inline confirmation.
- The bot token lives only in a private config file (`0600` on macOS or a
  current-user-only ACL on Windows).
- The Codex child process never receives `TELEGRAM_*` environment variables.
- Codex works inside explicitly configured runtime roots.
- Approval requests are returned to the paired owner in Telegram.
- Destructive commands and deletions require two confirmations.
- Files may leave the computer only from the outbox and only after confirmation.
- Generated media is accepted only from explicitly trusted Codex media roots,
  then copied into the outbox and sent automatically to the paired owner.
- Attachments are untrusted input and are never treated as instructions.

## Never do this

- Do not paste a bot token into an issue, pull request, screenshot, prompt, or log.
- Do not commit `receiver.env`, state files, pairing files, logs, or local sessions.
- Do not expose the bot in a group chat.
- Do not enable fully automatic approvals for a remotely controlled agent.

If a credential is accidentally published, revoke it at its provider and replace
the private local value. Do not post the credential in a security report.

## Reporting a vulnerability

Open a GitHub issue containing reproduction steps but no secrets, personal data,
tokens, session content, or private filesystem paths.
