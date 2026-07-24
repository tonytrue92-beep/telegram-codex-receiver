# Telegram Codex Receiver

Безопасный Telegram-пульт для локального Codex на macOS. Вы пишете задачу боту,
приемщик передает ее в Codex App Server на вашем Mac, показывает ход ответа,
возвращает запросы разрешений кнопками и сохраняет контекст между сообщениями.

> Проект создан и принадлежит **Anton Polakov (Антон Поляков)**.
> Copyright © 2026 Anton Polakov. Лицензия: [MIT](LICENSE).

## Что умеет

- привязывает ровно одного владельца и только приватный Telegram-чат;
- показывает общие сессии Codex через `/sessions`;
- безопасно ответвляет выбранную Desktop/CLI-сессию для работы из Telegram;
- принимает текст, изображения и документы до 20 МБ;
- распознает созданные Codex изображения и автоматически отправляет их в Telegram;
- показывает поток ответа Codex в обновляемом Telegram-сообщении;
- возвращает запросы разрешений кнопками в Telegram;
- требует двойное подтверждение разрушительных команд и удалений;
- отправляет файлы только из выделенного outbox и только после подтверждения;
- работает в фоне через штатный macOS `launchd`;
- не передает токен бота дочернему процессу Codex.

## Как это работает

```text
Telegram owner
      │ long polling + inline approvals
      ▼
Telegram Codex Receiver
      │ JSONL protocol over stdio
      ▼
Codex App Server
      │ workspace-scoped access
      ▼
Your local Mac workspace
```

Приемщик не является облачным агентом. Telegram используется как интерфейс, а
сам Codex и рабочие файлы остаются на вашем Mac. Подробности:
[архитектура](docs/architecture.md) и [модель безопасности](SECURITY.md).

## Требования

- macOS;
- Python 3.10+;
- установленный Codex CLI;
- выполненный `codex login`;
- Telegram-бот, созданный через BotFather.

Проверенная связка прототипа: macOS, Python 3.14 и Codex CLI 0.144.0.
App Server развивается, поэтому после обновления Codex всегда запускайте
диагностику.

## Установка вручную

```bash
git clone https://github.com/tonytrue92-beep/telegram-codex-receiver.git
cd telegram-codex-receiver
python3 scripts/install.py prepare
```

Команда `prepare` создает приватные каталоги, виртуальное окружение, конфиг и
LaunchAgent, но еще ничего не запускает.

Дальше:

1. Откройте путь к `receiver.env`, который напечатал установщик.
2. Локально вставьте токен после `TELEGRAM_BOT_TOKEN=` и сохраните файл.
3. Не присылайте токен в Codex, Telegram, issue или скриншоте.
4. Выполните:

```bash
python3 scripts/install.py doctor
python3 scripts/install.py pair
python3 scripts/install.py activate
```

Команда `pair` напечатает одноразовый код. Отправьте боту `/pair КОД` и нажмите
кнопку подтверждения. Полная пошаговая инструкция:
[docs/installation.md](docs/installation.md).

## Команда для Codex: установить автоматически

Скопируйте этот текст в локальный Codex:

```text
Установи Telegram Codex Receiver из публичного репозитория
https://github.com/tonytrue92-beep/telegram-codex-receiver.

Сначала прочитай AGENTS.md, SECURITY.md и prompts/INSTALL-WITH-CODEX.md.
Проверь, что macOS, Python 3.10+, Codex CLI установлен и codex login status успешен.
Клонируй репозиторий во временную папку, запусти тесты и scripts/audit_release.py,
затем выполни python3 scripts/install.py prepare.

Не проси и не читай токен Telegram. После prepare покажи мне путь к приватному
receiver.env и остановись, пока я сам локально не вставлю токен и не напишу
«готово». После этого выполни doctor, pair и activate, проведи меня через /pair,
проверь launchd status и команды бота /status, /sessions и тестовую задачу.
Не используй sudo, не меняй другие Telegram-боты и не трогай чужие LaunchAgent.
```

Codex обязан остановиться на приватном шаге с токеном. Это часть установки, а
не поломка автоматизации.

## Команды бота

| Команда | Назначение |
|---|---|
| обычный текст | задача в текущей сессии |
| `/new` | новая Telegram-сессия |
| `/sessions` | общие локальные сессии Codex |
| `/use НОМЕР` | выбрать сессию |
| `/status` | безопасный статус |
| `/cancel` | остановить текущую задачу |
| `/send ПУТЬ` | предложить файл из outbox |
| `/help` | справка |

## Управление сервисом

```bash
python3 scripts/install.py status
python3 scripts/install.py doctor
python3 scripts/install.py deactivate
python3 scripts/install.py activate
```

`deactivate` останавливает только этот LaunchAgent и сохраняет код, конфиг,
привязку и рабочие файлы.

## Статус проекта

Это рабочий публичный прототип `1.0.1`. Перед публикацией дерево проверяется
юнит-тестами и отдельным аудитом на токены, ключи, локальные пути и runtime-файлы.

Важные документы:

- [установка](docs/installation.md);
- [эксплуатация](docs/operation.md);
- [архитектура](docs/architecture.md);
- [решение проблем](docs/troubleshooting.md);
- [безопасность](SECURITY.md);
- [правообладатель](COPYRIGHT.md).
