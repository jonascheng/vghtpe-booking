"""Fake `agy acp` stdio server for tests (never contacts any network or real agent)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any


def _log(path: str | None, entry: dict[str, Any]) -> None:
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")


def _send(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def _read() -> dict[str, Any] | None:
    line = sys.stdin.readline()
    if not line:
        return None
    msg: dict[str, Any] = json.loads(line)
    return msg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log")
    ap.add_argument("--reply", default="1234")
    ap.add_argument("--init-delay", type=float, default=0.0)
    ap.add_argument("--prompt-delay", type=float, default=0.0)
    ap.add_argument("--session-error", default=None)
    ap.add_argument("--die-on-prompt", action="store_true")
    ap.add_argument("--probe-requests", action="store_true")
    args = ap.parse_args()
    _log(
        args.log,
        {
            "kind": "start",
            "argv": sys.argv[1:],
            "cwd": os.getcwd(),
            "listing": sorted(os.listdir(".")),
        },
    )
    while True:
        msg = _read()
        if msg is None:
            return 0
        _log(args.log, {"kind": "in", "msg": msg})
        method = msg.get("method")
        if method == "initialize":
            time.sleep(args.init_delay)
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": msg["id"],
                    "result": {
                        "protocolVersion": 1,
                        "agentCapabilities": {"promptCapabilities": {"image": True}},
                    },
                }
            )
        elif method == "session/new":
            if args.session_error:
                _send(
                    {
                        "jsonrpc": "2.0",
                        "id": msg["id"],
                        "error": {"code": -32603, "message": args.session_error},
                    }
                )
            else:
                _send({"jsonrpc": "2.0", "id": msg["id"], "result": {"sessionId": "s1"}})
        elif method == "session/prompt":
            if args.die_on_prompt:
                return 3
            if args.probe_requests:
                _send(
                    {
                        "jsonrpc": "2.0",
                        "id": 900,
                        "method": "session/request_permission",
                        "params": {
                            "sessionId": "s1",
                            "toolCall": {"toolCallId": "t"},
                            "options": [],
                        },
                    }
                )
                _send(
                    {
                        "jsonrpc": "2.0",
                        "id": 901,
                        "method": "fs/read_text_file",
                        "params": {"sessionId": "s1", "path": "/etc/hosts"},
                    }
                )
                for _ in range(2):
                    _log(args.log, {"kind": "client_reply", "msg": _read()})
            time.sleep(args.prompt_delay)
            _send(
                {
                    "jsonrpc": "2.0",
                    "method": "session/update",
                    "params": {
                        "sessionId": "s1",
                        "update": {
                            "sessionUpdate": "agent_message_chunk",
                            "content": {"type": "text", "text": args.reply},
                        },
                    },
                }
            )
            _send({"jsonrpc": "2.0", "id": msg["id"], "result": {"stopReason": "end_turn"}})


if __name__ == "__main__":
    raise SystemExit(main())
