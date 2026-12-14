# Bitrix Framework / Bitrix24 — правила для агента

## Источник правды по API: BxMCP
- `POST https://bxmcp.zork-dev.com/` — MCP-сервер с индексом реального кода **Bitrix Framework (УС «Бизнес»)** и официальной документации: ~105k функций, ~19k классов, ~816 компонентов, ~13.5k чанков документации. **Это БУС.**
- `POST https://b24mcp.zork-dev.com/` — тот же MCP-сервер, но на ядре **коробочной Bitrix24**: ~268k функций, ~50k классов (crm, im, socialnetwork, tasks, disk, bizproc, calendar, sign, rpa...). **Это Б24-коробка, НЕ БУС и НЕ облако.**
- Выбирай по контексту задачи: проект на УС → bxmcp, проект на B24-коробке → b24mcp. Облачный B24 (REST `*.bitrix24.*`) ни один из них не покрывает.
- Используй для проверки сигнатур, имён методов, параметров событий — вместо угадывания по памяти. Health: `GET /health`.

## Ядро — не трогаем
- `/bitrix/modules/`, `/bitrix/components/bitrix/`, `/bitrix/templates/` ядра — read-only. Любое изменение ядра умрёт на обновлении.
- Кастом: `local/` (`local/modules/`, `local/components/`, `local/templates/`, `local/php_interface/`) или `bitrix/php_interface/` в старых проектах.
- Копию компонента/шаблона — через кастомный namespace, не правкой в `components/bitrix/`.

## API и архитектура
- D7 (ORM, `\Bitrix\Main`, Highload-блоки) — предпочтителен. Старое ядро (`CIBlockElement::GetList` и т.п.) — только там, где D7-аналога нет.
- Инфоблоки vs Highload-блоки: HL — для справочников и тяжёлых данных без SEO/прав; инфоблоки — где нужны права, SEO, выгрузки, `detail page`.
- События — через `EventManager` (`AddEventHandler`), не monkey-patch.
- Агенты (`CAgent`) — для фоновых задач; долгие операции — очередь/агенты, не веб-запрос.
- Кэш: `\Bitrix\Main\Data\Cache` / `cache.php` в компонентах. Сброс — тегированный, не `clear_all`.
- `CSite::`, `LANGUAGE_ID`, `SITE_ID` — помни про многосайтовость; `LANG` в CLI-контексте часто = site id.

## Данные
- Прямые SQL — только через `$DB->Query` с экранированием или `\Bitrix\Main\DB\Connection`; предпочитай ORM.
- Файлы — через `CFile`/`b_file`, не голый `file_put_contents` в `upload/`.
- Миграции схемы — в проектных конвенциях; `b_option` для настроек модуля.

## B24-специфика
- REST: webhooks/inbound vs OAuth-приложение — смотри контекст проекта; batch (`batch` метод) для массовых операций.
- Смарт-процессы (`crm.automation`, factory API) — через `Bitrix\Crm\Service\Factory`, не прямые таблицы.
- Долгие REST-задачи — с учётом лимита 50 элементов на запрос и rate limits портала.

## Проверки
- PHP-версия проекта — смотри `php -v`/`composer.json`, не предполагай.
- `.settings.php` / `dbconn.php` — секреты, в коммиты не попадают (обычно в .gitignore).
- `debug`/`display_errors` на проде — должен быть выключен.
