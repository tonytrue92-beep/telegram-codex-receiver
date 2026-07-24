# Решение проблем

## Codex App Server stopped during the turn

Причина обычно в завершении дочернего App Server, несовместимом обновлении
протокола или конфликте с активной сессией.

1. Выполните `python3 scripts/install.py doctor`.
2. Проверьте `codex --version` и `codex login status`.
3. Создайте новую ветку командой `/new`.
4. Не запускайте задачу одновременно в одной сессии из Desktop/CLI и Telegram.
5. После обновления Codex повторите `prepare`, тесты и `doctor`.

Приемщик не сохраняет stderr App Server, потому что там могут появляться
локальные пути или модельный текст.

## `/sessions` ничего не показывает

Убедитесь, что используется тот же macOS-пользователь и та же Codex home.
Диагностика должна видеть авторизованный Codex. Архивные сессии не выводятся.

Статус «не загружена» означает, что сессия существует, но не загружена текущим
App Server приемщика.

## Бот молчит

- проверьте `status`;
- выполните `doctor`;
- убедитесь, что пишете в приватный чат и завершили `/pair`;
- убедитесь, что у бота нет webhook;
- проверьте приватные logs, не публикуя их целиком.

## `Another receiver instance already owns this config`

Один config может обслуживаться только одним процессом. Остановите ручной
экземпляр или LaunchAgent, затем запустите ровно один вариант.

## Config permissions must be 0600

```bash
chmod 600 ~/.config/telegram-codex-receiver/receiver.env
```

Не размещайте config на общем диске и не заменяйте его symlink.

## Переустановка

`prepare` сохраняет существующий `receiver.env`. Затем выполните:

```bash
python3 scripts/install.py doctor
python3 scripts/install.py activate
```

Команда `activate` перезапускает только LaunchAgent этого проекта.
