# Telegram Codex Receiver

Безопасный Telegram-пульт для локального Codex на macOS и Windows. Вы пишете
задачу боту, приемщик передает ее в Codex App Server на вашем компьютере,
показывает ход ответа,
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
- сохраняет новые задачи в FIFO-очереди, пока Codex занят;
- восстанавливает завершенный ход после перезапуска без автоматического
  повторного выполнения;
- показывает структурированные вопросы и варианты ответа Codex кнопками;
- умеет сначала согласовать план через `/plan`;
- возвращает запросы разрешений кнопками в Telegram;
- требует двойное подтверждение разрушительных команд и удалений;
- отправляет файлы только из выделенного outbox и только после подтверждения;
- работает в фоне через macOS `launchd` или Windows Task Scheduler;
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
Your local workspace
```

Приемщик не является облачным агентом. Telegram используется как интерфейс, а
сам Codex и рабочие файлы остаются на вашем компьютере. Подробности:
[архитектура](docs/architecture.md) и [модель безопасности](SECURITY.md).

## Требования

- macOS или Windows 10/11;
- Python 3.10+;
- установленный Codex CLI;
- выполненный `codex login`;
- Telegram-бот, созданный через BotFather.

Релиз тестируется в GitHub Actions на macOS и Windows с Python 3.11 и 3.13.
App Server развивается, поэтому после обновления Codex всегда запускайте
диагностику.

## Установка на macOS

```bash
git clone https://github.com/tonytrue92-beep/telegram-codex-receiver.git
cd telegram-codex-receiver
python3 scripts/install.py prepare
```

## Установка на Windows

Откройте обычный PowerShell, не от имени администратора:

```powershell
git clone https://github.com/tonytrue92-beep/telegram-codex-receiver.git
Set-Location telegram-codex-receiver
py -3 scripts\install.py prepare
```

Команда `prepare` создает приватные каталоги, виртуальное окружение и конфиг,
но еще ничего не запускает. На macOS она подготавливает LaunchAgent, а на
Windows автозапуск позднее создается в Task Scheduler.

Дальше:

1. Откройте путь к `receiver.env`, который напечатал установщик.
2. Локально вставьте токен после `TELEGRAM_BOT_TOKEN=` и сохраните файл.
3. Не присылайте токен в Codex, Telegram, issue или скриншоте.
4. Выполните команды для своей системы.

macOS:

```bash
python3 scripts/install.py doctor
python3 scripts/install.py pair
python3 scripts/install.py activate
```

Windows PowerShell:

```powershell
py -3 scripts\install.py doctor
py -3 scripts\install.py pair
py -3 scripts\install.py activate
```

Также доступна PowerShell-обертка `scripts\install.ps1` для систем, где
выполнение локальных `.ps1` разрешено политикой.

Команда `pair` напечатает одноразовый код. Отправьте боту `/pair КОД` и нажмите
кнопку подтверждения. Полная пошаговая инструкция:
[docs/installation.md](docs/installation.md).

## Команда для Codex: установить автоматически

Скопируйте этот текст в локальный Codex:

```text
Установи Telegram Codex Receiver из публичного репозитория
https://github.com/tonytrue92-beep/telegram-codex-receiver.

Сначала прочитай AGENTS.md, SECURITY.md и prompts/INSTALL-WITH-CODEX.md.
Определи ОС: поддерживаются macOS и Windows 10/11. Проверь Python 3.10+,
Codex CLI и успешный codex login status.
Клонируй репозиторий во временную папку, запусти тесты и scripts/audit_release.py,
затем выполни установку: python3 scripts/install.py prepare на macOS либо
py -3 scripts\install.py prepare на Windows.

Не проси и не читай токен Telegram. После prepare покажи мне путь к приватному
receiver.env и остановись, пока я сам локально не вставлю токен и не напишу
«готово». После этого выполни doctor, pair и activate командами моей ОС, проведи
меня через /pair, проверь launchd или Task Scheduler status и команды бота
/status, /sessions и тестовую задачу. Не используй sudo или права администратора,
проверь /queue, /plan и /recover, не меняй другие Telegram-боты и не трогай
чужие LaunchAgent или scheduled task.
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
| `/queue` | посмотреть ожидающие задачи |
| `/queue cancel НОМЕР` | удалить задачу из очереди |
| `/queue clear` | очистить очередь |
| `/plan ЗАДАЧА` | согласовать план до изменений |
| `/recover` | проверить незавершенный ход или доставку |
| `/recover resend` | повторно отправить сохраненный ответ |
| `/recover discard` | удалить запись восстановления |
| `/cancel` | остановить текущую задачу |
| `/send ПУТЬ` | предложить файл из outbox |
| `/help` | справка |

## Управление сервисом

macOS:

```bash
python3 scripts/install.py status
python3 scripts/install.py doctor
python3 scripts/install.py deactivate
python3 scripts/install.py activate
```

Windows PowerShell:

```powershell
py -3 scripts\install.py status
py -3 scripts\install.py doctor
py -3 scripts\install.py deactivate
py -3 scripts\install.py activate
```

`deactivate` останавливает только сервис этого проекта и сохраняет код, конфиг,
привязку и рабочие файлы. На Windows задание Task Scheduler удаляется и заново
создается при следующем `activate`.

## Статус проекта

Это рабочий публичный прототип `1.2.0`. Перед публикацией дерево проверяется
юнит-тестами и отдельным аудитом на токены, ключи, локальные пути и runtime-файлы.

Важные документы:

- [установка](docs/installation.md);
- [эксплуатация](docs/operation.md);
- [архитектура](docs/architecture.md);
- [решение проблем](docs/troubleshooting.md);
- [безопасность](SECURITY.md);
- [правообладатель](COPYRIGHT.md).
