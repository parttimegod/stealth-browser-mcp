# stealth-browser-mcp

An agent that browses with an automation browser gets stopped by bot checks on ordinary sites. This MCP server gives the agent the browser that is already installed on the machine (Edge, Chrome or Brave), with a persistent profile, and parks its window off-screen so it stays out of the way. When a page turns out to be a bot challenge or a CAPTCHA, the server says so. When the agent needs you for a challenge or a login, it calls `browser_handoff`, the window comes on-screen, you do the step, and the agent carries on.

It never tries to solve a challenge. This is the start of what the agent gets back from `browser_navigate` when a page is a challenge (an excerpt, the format comes from `server.py`):

```
URL: https://example.com/
Title: Just a moment...
HTTP status: 403
BOT CHALLENGE / CAPTCHA DETECTED: title: Just a moment...; HTTP 403 with a near-empty page
Do not try to solve or bypass it. Call browser_handoff so the user can handle it.
```

After these lines the report has a line saying that the page content is untrusted web data, then the accessibility snapshot of the page with refs such as `[ref=e12]`. `browser_snapshot` returns the same report for the current page, without the HTTP status line.

The agent then calls `browser_handoff` with a reason. The window moves on-screen and in front, the agent asks you to do the step, and after your confirmation it calls `browser_snapshot` and `browser_hide`. Cookies and logins stay in the profile, so the next visit starts where this one ended.

The engine is [Patchright](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright-python), a Playwright fork that removes the usual automation traces, driving the real installed browser instead of a bundled one. Clicks follow a two-segment mouse path and typing uses varying key delays.

## Setup

You need Python 3.11 or newer and Edge, Chrome or Brave installed.

```powershell
git clone https://github.com/parttimegod/stealth-browser-mcp
cd stealth-browser-mcp
python -m venv .venv
.venv\Scripts\python -m pip install -e .
claude mcp add -s user stealth-browser -- "$PWD\.venv\Scripts\python.exe" -m stealth_browser_mcp
```

Any MCP client that starts a stdio server works the same way. The command is `python -m stealth_browser_mcp`, or the `stealth-browser-mcp` script that pip installs.

Settings are environment variables, read when the server starts:

| Variable | Default | Meaning |
|---|---|---|
| `SBM_CHANNEL` | `msedge` | `msedge`, `chrome`, `brave` (finds a standard install) or `chromium` (the one Patchright bundles) |
| `SBM_EXECUTABLE` | unset | Path to any Chromium-based browser. Overrides `SBM_CHANNEL` |
| `SBM_OFFSCREEN` | `1` | `0` opens the window on screen |
| `SBM_HEADLESS` | `0` | `1` runs headless. Sites detect it more easily, so I do not recommend it |
| `SBM_PROFILE_DIR` | `%LOCALAPPDATA%\stealth-browser-mcp\profile` | Folder of the persistent profile |

With `SBM_CHANNEL=brave` the server stops at start if it cannot find `brave.exe` in Program Files or the local app folder. Set `SBM_EXECUTABLE` in that case.

## Tools

Arguments are listed with their defaults. An argument without a default is required.

- `browser_navigate(url, wait_until="load", max_chars=8000)`: open a URL in the current tab. `wait_until` is `load`, `domcontentloaded` or `networkidle`. A URL without a scheme gets `https://`.
- `browser_snapshot(max_chars=15000)`: the report for the current page, as described above.
- `browser_get_text(selector="body", max_chars=20000)`: visible text of the first match of a CSS selector.
- `browser_click(ref=None, selector=None, button="left", double=False, snapshot=True)`: click a ref or a CSS selector along a human-like mouse path. One of `ref` and `selector` is needed, and `ref` wins if both are given.
- `browser_type(text, ref=None, selector=None, clear=True, submit=False, snapshot=True)`: click a field and type with varying key timing. `clear` empties the field first, `submit` presses Enter afterwards.
- `browser_press(key, snapshot=False)`: press a key or chord on the focused element, for example `Enter` or `Control+A`.
- `browser_select(values, ref=None, selector=None)`: choose options in a `<select>` by value or label. `values` is a list.
- `browser_hover(ref=None, selector=None)`: move the mouse over an element.
- `browser_scroll(direction="down", amount=700)`: scroll with the mouse wheel. `direction` is `up` or `down`, `amount` is in pixels.
- `browser_wait(seconds=None, text=None, timeout=30)`: with `seconds`, wait that long, at most 30 seconds (1 second if neither argument is given). With `text`, wait until the text is visible, for up to `timeout` seconds. The 30 second cap applies only to fixed waits, not to the text timeout.
- `browser_screenshot(full_page=False)`: JPEG of the viewport, or of the full page.
- `browser_navigate_back()`: go back in history.
- `browser_tabs(action="list", index=None, url=None)`: `action` is `list`, `new` (optional `url`), `select` (needs `index`) or `close` (`index`, default the current tab).
- `browser_handoff(reason)`: bring the window on-screen so you can act. The `reason` is passed on to you, and the reply names the configured browser.
- `browser_hide()`: park the window off-screen again. The browser keeps running.
- `browser_status()`: engine, mode, profile and current page.
- `browser_close()`: close the browser. The profile stays on disk.

`snapshot=True` on `browser_click` and `browser_type` returns the page report after the action. `browser_get_text` and the snapshots start with a line that marks the content as untrusted web data.

## Signing in once

Brave and Chrome encrypt cookies and saved passwords with app-bound encryption. Only the normal browser can read them, so a copied profile does not carry its logins over. On 2026-12-05 I tried it with a copy of a real Brave profile and none of the cookies or saved passwords could be used.

Sessions created inside the server's own window are kept. Close the server's browser (`browser_close`), then open the same profile on screen and sign in:

```powershell
python -m stealth_browser_mcp.login youtube.com github.com
```

The window opens with those sites in tabs. Close it when you are done. During a session, `browser_handoff` does the same job.

`login.py` reads `SBM_CHANNEL` and `SBM_PROFILE_DIR` from its own environment, so it only fills the profile your server uses if both programs get the same values. `brave-login.ps1` sets `SBM_CHANNEL=brave` and `SBM_PROFILE_DIR=%LOCALAPPDATA%\stealth-browser-mcp\brave-profile`, and starts the `.venv` of this folder. Register the server with the same two values:

```powershell
claude mcp add -s user -e SBM_CHANNEL=brave -e "SBM_PROFILE_DIR=$env:LOCALAPPDATA\stealth-browser-mcp\brave-profile" stealth-browser -- "$PWD\.venv\Scripts\python.exe" -m stealth_browser_mcp
.\brave-login.ps1 youtube.com github.com
```

With the default Edge setup, run `python -m stealth_browser_mcp.login` without setting either variable.

## Why this engine

On 2026-12-05 I ran four detection pages (deviceandbrowserinfo, sannysoft, browserscan, CreepJS) through each engine with the same measuring code, [bench/engines_bench.py](bench/engines_bench.py). The table shows the second of two rounds, from the files in `bench/results-2026-12-05`.

| Engine | Mode | deviceandbrowserinfo | sannysoft failures | browserscan | CreepJS headless / stealth |
|---|---|---|---|---|---|
| **Patchright + Edge** | headed | clean | 0 | Normal | 0% / 0% |
| **Patchright + Edge** | off-screen | clean | 0 | Normal | 0% / 0% |
| Patchright + Edge | headless | bot (`hasBotUserAgent`) | 3 | Robot | 67% / 0% |
| Zendriver + Edge | headed | bot (`hasInconsistentWorkerValues`) | 0 | Normal | 0% / 0% |
| Zendriver + Edge | off-screen | bot (`hasInconsistentWorkerValues`) | 0 | Normal | 0% / 0% |
| Zendriver + Edge | headless | clean | 0 | Normal | 33% / 0% |

The script also loads fingerprint.com, but I left that column out. It reads a `bot` field from the demo page, and I could not confirm that this field describes the visiting browser.

The first round, in `bench/results-2026-12-05-round1`, came out differently. There deviceandbrowserinfo flagged both Patchright runs for `hasInconsistentWorkerValues`, and it did not flag Zendriver headed. In the second round it was the other way around. So a single run of deviceandbrowserinfo is not stable for either engine.

My own observation, which the files do not prove: the Patchright flags in round 1 went away after I stopped passing a language and a time zone override. `engines_bench.py` as checked in does not set them for Patchright.

Camoufox and CloakBrowser have no result files in `bench/`, apart from the two round 1 files that record a failed Camoufox start (`BrowserType.launch: spawn UNKNOWN`). This is what I saw when I tried them that day, from my own notes: camoufox-mcp-server 2.7.3 (Camoufox beta.28) was flagged as a bot (`isPlaywright`) in headless mode and had 2 sannysoft failures. Camoufox 158 beta.41 did not start on this Windows machine (mozglue SxS error). CloakBrowser asked for a licence key even for free use, so I did not measure it.

I did not commit the screenshots. Fingerprinting sites print the visitor's IP address and location on the page.

## Limits and fair use

- The server does not solve CAPTCHAs and does not try to get past a challenge. It reports the challenge and waits for you.
- It detects challenge titles and texts, known challenge frames, and 403, 429 or 503 responses with a near-empty page. A login page is not detected. The agent decides when to call `browser_handoff` for it.
- A clean result on a test page says nothing about a real site. Sites change their checks, and the table above is one machine on one day.
- Respect the terms of service and the robots rules of every site you visit with it, and do not use it to get around a protection a site has put up on purpose.
- Page content is untrusted input. A page can contain text that tells the agent what to do. The server marks the text as untrusted, and the agent and its client still have to treat it that way.
- Tool calls run one at a time, in one browser. If the profile is locked by another process, the server falls back to a throwaway profile, and sessions made there are not kept. One profile cannot be open twice.
- Windows is the platform I developed and use it on. Brave auto-detection looks in Windows install folders only.

## Tests

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q
```

The unit tests in `tests/test_server.py` need no browser and no network. They cover challenge detection, ref and URL handling, snapshot truncation, the handoff message and the environment settings.

`tests/e2e.py` is a different thing: it drives real browsers over the MCP protocol against the live detection pages and a local form, and pytest does not collect it. Run it by hand with `python tests/e2e.py 3`, where the number is how many rounds to run. It uses a throwaway profile.

## How this was built

AI coding agents wrote most of the code under my direction. I decided what the tool should do and which rules it follows, and I reviewed and accepted every change.

## License

MIT, see [LICENSE](LICENSE). Turkish version: [README.tr.md](README.tr.md).
