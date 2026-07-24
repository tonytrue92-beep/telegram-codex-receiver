# Prompt: install with Codex

Передайте локальному Codex следующий запрос целиком:

```text
Установи Telegram Codex Receiver из публичного репозитория
https://github.com/tonytrue92-beep/telegram-codex-receiver.

Работай пошагово:
1. Прочитай AGENTS.md, SECURITY.md, README.md и docs/installation.md.
2. Проверь macOS, Python 3.10+, codex --version и codex login status.
3. Клонируй репозиторий во временный каталог.
4. Запусти python3 -m unittest discover -s tests -v.
5. Запусти python3 scripts/audit_release.py.
6. Выполни python3 scripts/install.py prepare.
7. Покажи мне путь к private receiver.env и остановись.

Не проси токен в чате, не читай его и не передавай аргументом команды. Я сам
локально вставлю токен в receiver.env и напишу «готово».

После моего «готово»:
8. Выполни python3 scripts/install.py doctor.
9. Выполни python3 scripts/install.py pair и покажи только одноразовый pairing code.
10. Проведи меня через /pair КОД и inline-подтверждение.
11. Выполни python3 scripts/install.py activate и status.
12. Проверь /status, /sessions, обычную задачу, отказ в approval и подтвержденную
    отправку тестового файла из outbox.

Не используй sudo. Не меняй чужие Telegram-боты, webhook, LaunchAgent, сервисы,
Codex-сессии и файлы вне каталогов проекта. Не ослабляй :workspace и on-request.
```
