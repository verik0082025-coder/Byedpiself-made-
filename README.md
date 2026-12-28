# VERZU DPI

Android-приложение с двумя независимыми механизмами:

- **YouTube и другие выбранные сайты:** ByeDPI через локальный Android VPN.
- **Telegram:** отдельный локальный MTProto-прокси TG-WS через WebSocket. Telegram подключается к нему по ссылке из приложения.

## Как включить Telegram

1. Запусти VERZU DPI.
2. Включи отдельный переключатель **TG WS** на главном экране и дождись статуса «TG WS туннель активен».
3. Нажми **«Подключить прокси в Telegram»** и подтверди добавление прокси в Telegram.
4. После этого сообщения и медиа Telegram должны идти через TG-WS; YouTube продолжает использовать ByeDPI.

Важно: одного системного значка VPN недостаточно. Telegram должен один раз принять локальный MTProto-прокси. Это отдельное соединение, оно не меняет прокси для остальных приложений.

## Ограничения

TG-WS использует WebSocket-маршрут через Cloudflare. Доступность зависит от сети и доступных маршрутов Cloudflare; работа не гарантируется каждым оператором. Приложение не предоставляет анонимность и не скрывает IP всего устройства. Telegram proxy влияет только на Telegram.

## Сборка

GitHub Actions собирает debug APK из закреплённого upstream-проекта. Открой вкладку **Actions**, выбери последний запуск **Build VERZU DPI with Telegram** и скачай artifact **VERZU-DPI-Telegram-APK**.

Исходная основа: [EwenLoy/ByeByeDPI-x-tg](https://github.com/EwenLoy/ByeByeDPI-x-tg), закреплённый commit `72a3f2e074e37c751e93f3a778308b4e7564006e`. Включённый TG-WS модуль основан на Flowseal/tg-ws-proxy и Android-порте amurcanov/tg-ws-proxy-android. Лицензии upstream сохранены.
