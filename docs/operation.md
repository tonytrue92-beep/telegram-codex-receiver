# Эксплуатация

## Каталоги

| Назначение | macOS | Windows |
|---|---|---|
| runtime | `~/.local/share/telegram-codex-receiver` | `%LOCALAPPDATA%\TelegramCodexReceiver\runtime` |
| private config | `~/.config/telegram-codex-receiver/receiver.env` | `%APPDATA%\TelegramCodexReceiver\receiver.env` |
| state и logs | `~/.local/state/telegram-codex-receiver` | `%LOCALAPPDATA%\TelegramCodexReceiver\state` |
| входящие файлы | `~/Telegram-Codex-Inbox` | `%USERPROFILE%\Telegram-Codex-Inbox` |
| подтвержденные исходящие | `~/Telegram-Codex-Outbox` | `%USERPROFILE%\Telegram-Codex-Outbox` |
| Codex workspace | `~/Codex-Telegram-Workspace` | `%USERPROFILE%\Codex-Telegram-Workspace` |

На macOS приватные каталоги имеют режим `0700`, конфиг и state-файлы — `0600`.
На Windows установщик отключает наследование ACL и оставляет полный доступ
только текущей учетной записи.

## Обычный сценарий

Отправьте боту обычный текст. Приемщик продолжит текущую Telegram-ветку. Пока
задача выполняется, обновляемое сообщение показывает уже полученную часть
ответа, а Telegram отображает статус набора.

Если Codex запрашивает действие, бот присылает точный объект, рабочую папку и
причину. Решение передается обратно только после нажатия кнопки.

## Общие сессии

`/sessions` показывает до 50 недавних незархивированных сессий Codex. `/use 3`
выбирает третью. На первой задаче приемщик форкает ее и дальше работает в своей
ветке. Активную сессию выбрать нельзя.

## Файлы

Входящие фото и документы сохраняются под безопасным случайным именем. Codex
получает явное предупреждение, что содержимое недоверенное.

Для отправки файла Codex помещает его в outbox и возвращает специальное
предложение. Приемщик запрещает symlink, скрытые файлы, config/database/key
форматы, превышение размера и известные сигнатуры секретов. Владелец видит имя,
размер и путь и подтверждает отправку кнопкой.

Для встроенной генерации изображений отдельный текстовый маркер не требуется.
Приемщик видит завершенное событие `imageGeneration`, проверяет, что `savedPath`
находится внутри `CODEX_GENERATED_MEDIA_ROOTS`, копирует файл в outbox и
сразу отправляет его привязанному владельцу. Подтверждение сохраняется для
обычных произвольных файлов из outbox, но не для результата `imageGeneration`.

## Обслуживание

```bash
python3 scripts/install.py doctor
python3 scripts/install.py status
python3 scripts/install.py deactivate
python3 scripts/install.py activate
```

На Windows используйте те же команды через
`py -3 scripts\install.py doctor|status|deactivate|activate`.

Остановка сохраняет все данные. Для обновления получите новую версию
репозитория, запустите `prepare`, затем `doctor` и `activate`.
