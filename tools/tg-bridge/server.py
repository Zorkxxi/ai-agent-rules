#!/usr/bin/env python3
"""tg-bridge — MCP stdio server: agent <-> Telegram bot bridge.

Tools:
  tg_ask(question, timeout_sec)  -> send question to owner chat, wait for reply
                                    (Telegram "reply to" the bot's message)
  tg_check(question_id)          -> non-blocking check for a pending answer
  tg_notify(text)                -> one-way notification

Config (env vars or ~/.config/tg-bridge/.env):
  TG_BOT_TOKEN   bot token from @BotFather          (required)
  TG_CHAT_ID     owner's numeric chat id            (required)
  TG_AGENT_NAME  agent label, e.g. "devin"/"codex"  (set via MCP registration env)

Message prefix is [host·agent:project]; without TG_AGENT_NAME — [host:project].
host = machine hostname, project = basename of the working dir the MCP
server was spawned in (the agent's workspace).

Only messages from TG_CHAT_ID are honored. Answers are matched via
reply_to_message.message_id == the id of the sent question message.
"""
import json
import os
import platform
import sys
import time
import urllib.request
import urllib.error

API = "https://api.telegram.org/bot{token}/{method}"
MAX_WAIT = 600          # hard cap for tg_ask timeout_sec
POLL_SLICE = 20         # getUpdates long-poll slice


def _load_env():
    cfg = {}
    path = os.environ.get(
        "TG_BRIDGE_CONFIG",
        os.path.join(os.path.expanduser("~"), ".config", "tg-bridge", ".env"),
    )
    try:
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    for k in ("TG_BOT_TOKEN", "TG_CHAT_ID", "TG_AGENT_NAME"):
        cfg[k] = os.environ.get(k, cfg.get(k, ""))
    return cfg


CFG = _load_env()
TOKEN = CFG["TG_BOT_TOKEN"]
CHAT_ID = CFG["TG_CHAT_ID"]
HOST = platform.node() or "host"
AGENT = CFG["TG_AGENT_NAME"]
PROJECT = os.path.basename(os.path.normpath(os.getcwd())) or ""
LABEL = f"{HOST}·{AGENT}:{PROJECT}" if AGENT else f"{HOST}:{PROJECT}"
LABEL = LABEL.rstrip(":")


def _api(method, **params):
    url = API.format(token=TOKEN, method=method)
    data = json.dumps(params).encode()
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=params.get("timeout", 0) + 10) as r:
            return json.loads(r.read())
    except urllib.error.URLError as e:
        return {"ok": False, "error": str(e)}


def _send(text):
    """sendMessage -> message_id or None"""
    r = _api("sendMessage", chat_id=CHAT_ID, text=f"[{LABEL}] {text}")
    if r.get("ok"):
        return r["result"]["message_id"]
    return None


_offset = None          # our own getUpdates cursor (per-consumer state)
_pending = {}           # question message_id -> True while awaiting answer


def _updates(timeout=0):
    """fetch new updates, advance cursor, return list"""
    global _offset
    params = {"timeout": timeout, "limit": 100}
    if _offset is not None:
        params["offset"] = _offset
    r = _api("getUpdates", **params)
    if not r.get("ok"):
        return []
    out = r["result"]
    if out:
        _offset = out[-1]["update_id"] + 1
    return out


def _drain_stale():
    """skip backlog so only fresh replies are watched"""
    global _offset
    r = _api("getUpdates", offset=-1, limit=1, timeout=0)
    if r.get("ok") and r["result"]:
        _offset = r["result"][-1]["update_id"] + 1


def _find_reply(updates, msg_id):
    for u in updates:
        m = u.get("message") or {}
        rep = m.get("reply_to_message") or {}
        chat = m.get("chat") or {}
        if str(chat.get("id")) == str(CHAT_ID) and rep.get("message_id") == msg_id:
            return (m.get("text") or "").strip() or "(non-text reply)"
    return None


def tg_ask(question, timeout_sec=240):
    mid = _send(question + "\n\n💬 ответь реплаем")
    if mid is None:
        return {"status": "error", "error": "sendMessage failed"}
    _pending[mid] = True
    deadline = time.time() + min(int(timeout_sec or 240), MAX_WAIT)
    while time.time() < deadline:
        wait = min(POLL_SLICE, max(1, int(deadline - time.time())))
        ans = _find_reply(_updates(timeout=wait), mid)
        if ans is not None:
            _pending.pop(mid, None)
            return {"status": "answered", "answer": ans}
    return {"status": "timeout", "question_id": mid}


def tg_check(question_id):
    mid = int(question_id)
    ans = _find_reply(_updates(timeout=0), mid)
    if ans is not None:
        _pending.pop(mid, None)
        return {"status": "answered", "answer": ans}
    if mid in _pending:
        return {"status": "waiting", "question_id": mid}
    return {"status": "unknown", "question_id": mid,
            "hint": "not asked in this session — re-send with tg_ask"}


def tg_notify(text):
    mid = _send(text)
    return {"status": "ok" if mid else "error", "message_id": mid}


TOOLS = {
    "tg_ask": {
        "description": "Ask the user a question via Telegram. Waits up to "
                       "timeout_sec for a reply (user must reply-to the bot "
                       "message). On timeout returns question_id for tg_check.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "timeout_sec": {"type": "integer", "default": 240},
            },
            "required": ["question"],
        },
        "fn": lambda a: tg_ask(a.get("question", ""), a.get("timeout_sec", 240)),
    },
    "tg_check": {
        "description": "Non-blocking check whether the user answered a "
                       "question previously sent via tg_ask (question_id "
                       "returned on timeout).",
        "inputSchema": {
            "type": "object",
            "properties": {"question_id": {"type": "integer"}},
            "required": ["question_id"],
        },
        "fn": lambda a: tg_check(a["question_id"]),
    },
    "tg_notify": {
        "description": "Send a one-way notification to the user via Telegram "
                       "(progress, done, failure — no answer expected).",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
        "fn": lambda a: tg_notify(a.get("text", "")),
    },
}


def _reply(rid, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": rid}
    if error:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    # MCP stdio must be UTF-8 bytes regardless of Windows locale (cp1251)
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if not TOKEN or not CHAT_ID:
        sys.stderr.write("tg-bridge: TG_BOT_TOKEN / TG_CHAT_ID not set "
                         "(env or ~/.config/tg-bridge/.env)\n")
        sys.exit(1)
    _drain_stale()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        rid = req.get("id")
        meth = req.get("method")
        if rid is None:                    # notification — ignore
            continue
        if meth == "initialize":
            _reply(rid, {
                "protocolVersion": req.get("params", {}).get(
                    "protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "tg-bridge", "version": "1.0.0"},
            })
        elif meth == "ping":
            _reply(rid, {})
        elif meth == "tools/list":
            _reply(rid, {"tools": [
                {k: t[k] for k in ("description", "inputSchema")} | {"name": n}
                for n, t in TOOLS.items()
            ]})
        elif meth == "tools/call":
            p = req.get("params", {})
            tool = TOOLS.get(p.get("name"))
            if not tool:
                _reply(rid, error={"code": -32601,
                                   "message": "unknown tool"})
                continue
            try:
                res = tool["fn"](p.get("arguments") or {})
                _reply(rid, {"content": [{"type": "text",
                                          "text": json.dumps(res, ensure_ascii=False)}]})
            except Exception as e:
                _reply(rid, {"content": [{"type": "text",
                                          "text": f"error: {e}"}],
                             "isError": True})
        else:
            _reply(rid, error={"code": -32601,
                               "message": f"method not found: {meth}"})


if __name__ == "__main__":
    main()
