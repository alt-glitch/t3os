"""Gives Hermes what Claude Code and Codex get on a t3os PC: the notes about the PC in its
system prompt, the desktop tools, and a private screen for each session.

One Hermes gateway runs many sessions, and an MCP server belongs to the whole gateway. So this
starts one desktop_mcp.py for each session that uses the screen. The daemon t3os-spaced keeps the
screen while that process runs, and 30 minutes longer.
"""

import atexit
import json
import os
import re
import subprocess
import threading
from pathlib import Path

SERVER = ["/usr/bin/python3", "/usr/local/lib/t3os/desktop_mcp.py"]
NOTES = Path("/etc/t3os/AGENTS.md")
BY_KEY = Path("/tmp/t3os-spaces/by-key")
TOOLS_NOTE = """

In Hermes, the desktop tools have the prefix `t3os_`: `screen_info` is `t3os_screen_info`.
"""


def screen_key(session_id: str) -> str:
    """The name of the session's screen. t3os-space takes letters, digits and dashes."""
    return re.sub(r"[^A-Za-z0-9]", "-", session_id)[-64:]


class Desktop:
    """The desktop server of one session."""

    def __init__(self) -> None:
        self.process = subprocess.Popen(SERVER, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                        env={**os.environ, "T3OS_AGENT": "hermes"})
        self.lock = threading.Lock()
        self.last_id = 0

    def request(self, method: str, params: dict) -> dict:
        with self.lock:
            self.last_id += 1
            message = {"jsonrpc": "2.0", "id": self.last_id, "method": method, "params": params}
            self.process.stdin.write(json.dumps(message) + "\n")
            self.process.stdin.flush()
            line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("the desktop server stopped. Try again")
        return json.loads(line)["result"]

    def close(self) -> None:
        self.process.terminate()
        self.process.wait()


desktops: dict[str, Desktop] = {}
desktops_lock = threading.Lock()


def desktop_of(key: str) -> Desktop:
    with desktops_lock:
        if key not in desktops or desktops[key].process.poll() is not None:
            desktops[key] = Desktop()
        return desktops[key]


def close(session_id=None, **_) -> None:
    with desktops_lock:
        desktop = desktops.pop(screen_key(session_id or ""), None)
    if desktop:
        desktop.close()


def close_all() -> None:
    with desktops_lock:
        for desktop in desktops.values():
            desktop.close()
        desktops.clear()


def handler(tool: str):
    def call(args: dict, session_id: str = "", **_):
        key = screen_key(session_id)
        result = desktop_of(key).request("tools/call", {"name": tool, "arguments": args, "_meta": {"threadId": key}})
        text = "\n".join(part["text"] for part in result["content"] if part["type"] == "text")
        if result.get("isError"):
            return json.dumps({"error": text})
        images = [{"type": "image_url", "image_url": {"url": f"data:{part['mimeType']};base64,{part['data']}"}}
                  for part in result["content"] if part["type"] == "image"]
        if not images:
            return json.dumps({"result": text})
        summary = text or "A picture of the screen."
        return {"_multimodal": True, "content": [{"type": "text", "text": summary}, *images], "text_summary": summary}
    return call


def screen_env(session_id: str) -> dict:
    """The session's screen for its shell commands, as agent-shell.sh does it for the other agents."""
    env = {"T3OS_AGENT": "hermes"}
    try:
        env["DISPLAY"] = (BY_KEY / screen_key(session_id)).read_text().strip()
    except OSError:  # it has no screen yet
        pass
    return env


def register(ctx) -> None:
    server = Desktop()
    try:
        tools = server.request("tools/list", {})["tools"]
    finally:
        server.close()
    for tool in tools:
        name = f"t3os_{tool['name']}"
        ctx.register_tool(name, "t3os", {"name": name, "description": tool["description"],
                                         "parameters": tool["inputSchema"]}, handler(tool["name"]))
    ctx.register_system_prompt_section("t3os.notes", NOTES.read_text(encoding="utf-8") + TOOLS_NOTE)
    ctx.register_session_env(["DISPLAY", "T3OS_AGENT"], screen_env)
    ctx.register_hook("on_session_finalize", close)
    atexit.register(close_all)
