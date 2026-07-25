# Prompt: install with Codex

Передайте локальному Codex следующий запрос целиком:

```text
Установи Telegram Codex Receiver из публичного репозитория
https://github.com/tonytrue92-beep/telegram-codex-receiver.

Работай пошагово:
1. Прочитай AGENTS.md, SECURITY.md, README.md и docs/installation.md.
2. Определи ОС. Поддерживаются macOS и Windows 10/11. Проверь Python 3.10+,
   codex --version и codex login status.
3. Клонируй репозиторий во временный каталог.
4. На macOS запусти python3 -m unittest discover -s tests -v, на Windows —
   py -3 -m unittest discover -s tests -v.
5. Запусти scripts/audit_release.py тем же Python.
6. На macOS выполни python3 scripts/install.py prepare, на Windows —
   py -3 scripts\install.py prepare в PowerShell.
7. Покажи мне путь к private receiver.env и остановись.

Не проси токен в чате, не читай его и не передавай аргументом команды. Я сам
локально вставлю токен в receiver.env и напишу «готово».

После моего «готово»:
8. Выполни doctor установщиком для текущей ОС.
9. Выполни pair и покажи только одноразовый pairing code.
10. Проведи меня через /pair КОД и inline-подтверждение.
11. Выполни activate и status установщиком для текущей ОС.
12. Проверь `/status`, `/sessions`, обычную задачу, две задачи подряд через
    `/queue`, согласование через `/plan`, `/recover`, отказ в approval и
    подтвержденную отправку тестового файла из outbox.

Не используй sudo или запуск от администратора. Не меняй чужие Telegram-боты,
webhook, LaunchAgent, scheduled task, сервисы, Codex-сессии и файлы вне
каталогов проекта. Не ослабляй :workspace и on-request.
```
