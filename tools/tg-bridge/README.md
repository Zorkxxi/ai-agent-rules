# tg-bridge — MCP-мост «агент ↔ Telegram»

Агент задаёт вопросы и шлёт нотификации владельцу через TG-бота.
Нужен когда сессия идёт без присмотра: «я отошёл, вопросы в ТГ».

## Инструменты

| tool | что делает |
|---|---|
| `tg_ask(question, timeout_sec=240)` | шлёт вопрос, ждёт ответ-реплай до таймаута; по таймауту возвращает `question_id` |
| `tg_check(question_id)` | неблокирующая проверка ответа на ранее заданный вопрос |
| `tg_notify(text)` | односторонняя нотификация |

Ответ = **реплай** (Reply) на сообщение бота — по `reply_to_message` мост
точно знает, какому агенту/вопросу принадлежит ответ (мульти-агентность из коробки).

## Установка

1. Бот: `@BotFather` → `/newbot` → токен.
2. Написать боту `/start` со своего аккаунта.
3. Конфиг `~/.config/tg-bridge/.env` (НЕ в репу — токен секретный):

```ini
TG_BOT_TOKEN=123456:AAE...
TG_CHAT_ID=123456789          # см. getUpdates после /start
# TG_AGENT_NAME — НЕ задавать тут: его ставит MCP-регистрация (devin/codex)
```

Зависимостей нет — Python 3.9+, только stdlib. Транспорт: stdio, NDJSON.

## Подключение

**Codex** (`~/.codex/config.toml`):

```toml
[mcp_servers.tg]
command = "python"
args = ["D:\\Ai\\agent-rules\\tools\\tg-bridge\\server.py"]
env = { TG_AGENT_NAME = "codex" }
```

**Devin** (`.devin/mcp_config.json` в проекте или глобально):

```json
"mcpServers": {
  "tg": { "command": "python",
          "args": ["D:\\Ai\\agent-rules\\tools\\tg-bridge\\server.py"],
          "env": { "TG_AGENT_NAME": "devin" } }
}
```

Подпись в TG — `[машина·агент:проект]` (hostname + `TG_AGENT_NAME` + basename воркспейса):
`[workstation·devin:shop-backend]`, `[laptop·codex:mobile-app]` — видно кто, откуда и на какой машине.

Агентская сторона поведения — правило `tg-bridge.md` в этой репе.

## Замечания

- Long-poll `getUpdates` — вебхук/NAT-проброс не нужен, только outbound HTTPS к `api.telegram.org`.
- Каждый MCP-инстанс поллит самостоятельно; ответы маршрутизируются по `reply_to_message.message_id`.
- Чужие чаты игнорируются (whitelist по `TG_CHAT_ID`).
- `tg_ask` капнут на 600с; для долгих ожиданий — короткий `tg_ask` + цикл `tg_check` параллельно с работой.
