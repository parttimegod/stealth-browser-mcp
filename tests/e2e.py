"""End-to-end check through the MCP protocol: stealth on public bot-detection test pages
(repeated), interaction on a local page, and window handoff.

Usage: python tests/e2e.py [rounds]      (uses a throwaway profile, never the real one)
"""
import asyncio
import functools
import http.server
import json
import os
import re
import sys
import tempfile
import threading
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
FORM = """<!doctype html><title>Form test</title>
<form id=f onsubmit="event.preventDefault();document.getElementById('out').textContent='GOT:'+q.value+'|'+s.value">
<label>Query <input id=q></label>
<select id=s aria-label="Size"><option value=a>A</option><option value=b>B</option></select>
<button type=submit>Send</button></form><p id=out></p>
<a href="page2.html" target="_blank">Open new</a>"""


def text_of(res) -> str:
    return "\n".join(c.text for c in res.content if getattr(c, "text", None))


async def call(c, name, **args) -> str:
    r = await c.call_tool(name, args)
    if r.is_error:
        raise RuntimeError(f"{name}: {text_of(r)[:300]}")
    return text_of(r)


async def stealth_round(c) -> dict:
    r = {}
    await call(c, "browser_navigate", url="https://deviceandbrowserinfo.com/are_you_a_bot", max_chars=300)
    await call(c, "browser_wait", text="isBot", timeout=30)
    pre = (await call(c, "browser_get_text", selector="pre")).split("\n", 1)[1]
    j = json.loads(pre)
    r["dabi_isBot"] = j["isBot"]
    r["dabi_true"] = [k for k, v in j["details"].items() if v is True]

    await call(c, "browser_navigate", url="https://bot.sannysoft.com/", max_chars=300)
    await call(c, "browser_wait", seconds=6)
    body = await call(c, "browser_get_text")
    r["sannysoft_fail"] = len(re.findall(r"^(FAIL|WARN)$|\(failed\)", body, re.M))

    await call(c, "browser_navigate", url="https://www.browserscan.net/bot-detection", max_chars=300)
    await call(c, "browser_wait", seconds=12)
    body = await call(c, "browser_get_text")
    m = re.search(r"Test Results:\s*\n\s*(\S+)", body)
    r["browserscan"] = m.group(1) if m else None

    await call(c, "browser_navigate", url="https://abrahamjuliot.github.io/creepjs/", max_chars=300)
    await call(c, "browser_wait", seconds=20)
    body = await call(c, "browser_get_text")
    for key, pat in {"creep_like_headless": r"(\d+)%\s*like headless", "creep_headless": r"(?<!like )(\d+)%\s*headless",
                     "creep_stealth": r"(\d+)%\s*stealth"}.items():
        m = re.search(pat, body)
        r[key] = int(m.group(1)) if m else None

    await call(c, "browser_navigate", url="https://fingerprint.com/products/bot-detection/", max_chars=300)
    await call(c, "browser_wait", seconds=15)
    body = await call(c, "browser_get_text")
    m = re.search(r'"bot":\s*"(\w+)"', body)
    r["fpcom_bot"] = m.group(1) if m else None
    await call(c, "browser_close")
    return r


def stealth_ok(r: dict) -> bool:
    return (r["dabi_isBot"] is False and r["sannysoft_fail"] == 0 and r["browserscan"] == "Normal"
            and r["creep_headless"] == 0 and r["creep_stealth"] == 0 and r["fpcom_bot"] == "not_detected")


async def interaction(c, port: int) -> dict:
    out = {}
    snap = await call(c, "browser_navigate", url=f"http://127.0.0.1:{port}/form.html")
    ref = lambda role, name: re.search(rf'{role} "{name}"[^\n]*\[ref=(\w+)\]', snap).group(1)
    await call(c, "browser_type", ref=ref("textbox", "Query"), text="merhaba dünya", snapshot=False)
    await call(c, "browser_select", ref=ref("combobox", "Size"), values=["b"])
    await call(c, "browser_click", ref=ref("button", "Send"), snapshot=False)
    out["form_result"] = (await call(c, "browser_get_text", selector="#out")).split("\n", 1)[1]
    await call(c, "browser_click", ref=ref("link", "Open new"), snapshot=False)
    out["tabs"] = await call(c, "browser_tabs")
    await call(c, "browser_handoff", reason="(test) nothing, this is an automated check")
    out["visible_after_handoff"] = "window visible now: True" in await call(c, "browser_status")
    await call(c, "browser_hide")
    out["visible_after_hide"] = "window visible now: True" in await call(c, "browser_status")
    shot = await c.call_tool("browser_screenshot", {})
    out["screenshot_type"] = shot.content[0].type
    await call(c, "browser_close")
    return out


async def main(rounds: int) -> int:
    site = Path(tempfile.mkdtemp(prefix="sbm-site-"))
    (site / "form.html").write_text(FORM, encoding="utf-8")
    (site / "page2.html").write_text("<!doctype html><title>Second</title><h1>Second</h1>", encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    env = {k: os.environ[k] for k in ("SYSTEMROOT", "LOCALAPPDATA", "APPDATA", "USERPROFILE", "TEMP", "TMP", "PATH",
                                       "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA") if k in os.environ}
    env.update({k: v for k, v in os.environ.items() if k.upper().startswith("SBM_")})  # e.g. SBM_CHANNEL=brave
    env["SBM_PROFILE_DIR"] = tempfile.mkdtemp(prefix="sbm-test-profile-")
    params = StdioServerParameters(command=sys.executable, args=["-m", "stealth_browser_mcp"], env=env, cwd=str(ROOT))
    ok = True
    async with Client(params) as c:
        tools = [t.name for t in (await c.list_tools()).tools]
        print("tools:", len(tools), tools)
        for i in range(rounds):
            r = await stealth_round(c)
            good = stealth_ok(r)
            ok &= good
            print(f"stealth round {i + 1}: {'PASS' if good else 'FAIL'} {json.dumps(r, ensure_ascii=False)}")
        it = await interaction(c, srv.server_address[1])
        good = (it["form_result"] == "GOT:merhaba dünya|b" and "Second" in it["tabs"] and it["visible_after_handoff"]
                and not it["visible_after_hide"] and it["screenshot_type"] == "image")
        ok &= good
        print(f"interaction: {'PASS' if good else 'FAIL'} {json.dumps(it, ensure_ascii=False)}")
    srv.shutdown()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)))
