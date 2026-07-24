# Установка

## 1. Подготовьте Codex

```bash
codex --version
codex login status
python3 --version
```

Нужны macOS, Python 3.10+ и авторизованный Codex CLI.

## 2. Создайте Telegram-бота

В официальном BotFather создайте нового бота и получите токен. Токен — пароль:
не публикуйте его и не отправляйте в переписке с агентом.

## 3. Подготовьте приемщик

```bash
git clone https://github.com/tonytrue92-beep/telegram-codex-receiver.git
cd telegram-codex-receiver
python3 scripts/install.py prepare
```

Установщик:

- проверит macOS, Python и наличие Codex;
- создаст runtime в `~/.local/share/telegram-codex-receiver`;
- создаст config в `~/.config/telegram-codex-receiver`;
- создаст state и logs в `~/.local/state/telegram-codex-receiver`;
- создаст inbox, outbox и отдельный Codex workspace;
- установит Python-зависимости в собственный venv;
- подготовит и проверит LaunchAgent;
- запустит локальные тесты;
- не запустит сервис до проверки.

Существующий приватный конфиг не перезаписывается.

## 4. Вставьте токен локально

Откройте напечатанный установщиком `receiver.env`. Вставьте значение только в
эту строку:

```text
TELEGRAM_BOT_TOKEN=ваш_токен
```

Проверьте права:

```bash
chmod 600 ~/.config/telegram-codex-receiver/receiver.env
```

## 5. Запустите диагностику

```bash
python3 scripts/install.py doctor
```

Диагностика проверяет приватные права, Telegram `getMe`, отсутствие webhook,
авторизацию Codex и тестовый ephemeral App Server thread. Значение токена не
выводится.

Если у бота настроен webhook, удалите его в том сервисе, где он был создан.
Long polling и webhook одновременно не работают.

## 6. Привяжите владельца

```bash
python3 scripts/install.py pair
```

Команда напечатает шестизначный код на 10 минут. В приватном чате с ботом:

```text
/pair 123456
```

Затем нажмите inline-кнопку подтверждения. Код одноразовый.

## 7. Включите автозапуск

```bash
python3 scripts/install.py activate
python3 scripts/install.py status
```

Сервис запускается в пользовательской сессии macOS через
`io.github.antonpolakov.telegram-codex-receiver`. `sudo` не нужен.

## 8. Приемочный тест

В Telegram:

1. `/status`;
2. `/sessions`;
3. отправьте короткую тестовую задачу;
4. выберите свободную сессию через `/use НОМЕР`;
5. попросите создать файл в outbox и убедитесь, что бот спрашивает подтверждение;
6. запросите безопасную команду, затем отклоните разрешение.

После обновления Codex CLI снова выполните `doctor`.
