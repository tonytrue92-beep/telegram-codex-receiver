# Установка

## 1. Подготовьте Codex

```text
codex --version
codex login status
python3 --version     # macOS
py -3 --version       # Windows
```

Нужны macOS или Windows 10/11, Python 3.10+ и авторизованный Codex CLI.

## 2. Создайте Telegram-бота

В официальном BotFather создайте нового бота и получите токен. Токен — пароль:
не публикуйте его и не отправляйте в переписке с агентом.

## 3. Подготовьте приемщик

macOS:

```bash
git clone https://github.com/tonytrue92-beep/telegram-codex-receiver.git
cd telegram-codex-receiver
python3 scripts/install.py prepare
```

Windows PowerShell:

```powershell
git clone https://github.com/tonytrue92-beep/telegram-codex-receiver.git
Set-Location telegram-codex-receiver
py -3 scripts\install.py prepare
```

Установщик:

- проверит ОС, Python и наличие Codex;
- создаст runtime, config, state и logs в пользовательских каталогах ОС;
- создаст inbox, outbox и отдельный Codex workspace;
- установит Python-зависимости в собственный venv;
- подготовит LaunchAgent на macOS; на Windows Task Scheduler настраивается
  командой `activate`;
- выставит `0700`/`0600` на macOS или закрытые ACL текущего пользователя Windows;
- запустит локальные тесты;
- не запустит сервис до проверки.

Существующий приватный конфиг не перезаписывается.

## 4. Вставьте токен локально

Откройте напечатанный установщиком `receiver.env`. Вставьте значение только в
эту строку:

```text
TELEGRAM_BOT_TOKEN=ваш_токен
```

На macOS проверьте права:

```bash
chmod 600 ~/.config/telegram-codex-receiver/receiver.env
```

## 5. Запустите диагностику

```text
python3 scripts/install.py doctor       # macOS
py -3 scripts\install.py doctor         # Windows PowerShell
```

Диагностика проверяет приватные права, Telegram `getMe`, отсутствие webhook,
авторизацию Codex и тестовый ephemeral App Server thread. Значение токена не
выводится.

Если у бота настроен webhook, удалите его в том сервисе, где он был создан.
Long polling и webhook одновременно не работают.

## 6. Привяжите владельца

```text
python3 scripts/install.py pair         # macOS
py -3 scripts\install.py pair           # Windows PowerShell
```

Команда напечатает шестизначный код на 10 минут. В приватном чате с ботом:

```text
/pair 123456
```

Затем нажмите inline-кнопку подтверждения. Код одноразовый.

## 7. Включите автозапуск

```text
python3 scripts/install.py activate     # macOS
python3 scripts/install.py status

py -3 scripts\install.py activate       # Windows PowerShell
py -3 scripts\install.py status
```

На macOS сервис запускается через
`io.github.antonpolakov.telegram-codex-receiver`. На Windows создается
пользовательское задание `TelegramCodexReceiver`, запускаемое при входе в
систему. `sudo` и права администратора не нужны.

## 8. Приемочный тест

В Telegram:

1. `/status`;
2. `/sessions`;
3. отправьте две короткие задачи подряд и проверьте `/queue`;
4. выполните `/plan` для безопасной тестовой задачи;
5. проверьте `/recover`;
6. выберите свободную сессию через `/use НОМЕР`;
7. попросите создать файл в outbox и убедитесь, что бот спрашивает подтверждение;
8. запросите безопасную команду, затем отклоните разрешение.

После обновления Codex CLI снова выполните `doctor`.
