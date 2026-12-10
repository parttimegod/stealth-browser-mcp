"""Stealth engine benchmark: same diagnostic pages, same extraction, per engine and mode.

Usage: python engines_bench.py <engine> <headless|headed|offscreen> <outdir>
Engines: camoufox, patchright_edge, zendriver_edge
Writes <outdir>/<engine>-<mode>.json plus screenshots.
"""
import asyncio, json, re, sys, tempfile, time
from pathlib import Path

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
LOCALE = "tr-TR"

TESTS = {
    "dabi": "https://deviceandbrowserinfo.com/are_you_a_bot",
    "sannysoft": "https://bot.sannysoft.com/",
    "creepjs": "https://abrahamjuliot.github.io/creepjs/",
    "browserscan": "https://www.browserscan.net/bot-detection",
    "pixelscan": "https://pixelscan.net/",
    "fpcom": "https://fingerprint.com/products/bot-detection/",
}
EXTRA = ("pixelscan", "fpcom")
OFFSCREEN = ["--window-position=-2600,-2600", "--window-size=1366,900"]

SANNY_JS = """() => {
  const out = [];
  document.querySelectorAll('tr').forEach(tr => {
    const tds = tr.querySelectorAll('td');
    if (tds.length < 2) return;
    const bad = [...tds].some(td => td.classList.contains('failed') || td.classList.contains('warn')
                 || /^(FAIL|WARN)$/.test(td.innerText.trim()));
    if (bad) out.push(tds[0].innerText.trim() + ' = ' + tds[1].innerText.trim().slice(0, 60));
  });
  return out;
}"""


def parse_dabi(txt):
    try:
        j = json.loads(txt)
        return {"isBot": j.get("isBot"), "true_signals": [k for k, v in (j.get("details") or {}).items() if v is True]}
    except Exception:
        return {"raw": txt[:300]}


def parse_creep(txt):
    r = {}
    for key, pat in {"like_headless": r"(\d+)%\s*like headless", "headless": r"(?<!like )(\d+)%\s*headless",
                     "stealth": r"(\d+)%\s*stealth"}.items():
        m = re.search(pat, txt)
        r[key] = int(m.group(1)) if m else None
    if all(v is None for v in r.values()):
        i = txt.lower().find("headless")
        r["snippet"] = txt[max(0, i - 200): i + 300] if i >= 0 else txt[:300]
    return r


def kw_lines(txt, pat=r"(?i)(bot|automat|consistent|masking|headless|detected)"):
    return [l.strip()[:120] for l in txt.splitlines() if re.search(pat, l) and len(l.strip()) < 160][:12]


def parse_browserscan(txt):
    i = txt.find("Test Results")
    return {"snippet": txt[i: i + 160].replace("\n", " | ") if i >= 0 else None}


# ---------- Playwright-API engines (camoufox, patchright) ----------
async def pw_suite(page, out, shots):
    res = {}
    # dabi
    try:
        await page.goto(TESTS["dabi"], wait_until="domcontentloaded", timeout=60000)
        loc = page.locator("pre", has_text="isBot")
        await loc.wait_for(timeout=30000)
        res["dabi"] = parse_dabi(await loc.inner_text())
    except Exception as e:
        res["dabi"] = {"error": str(e)[:200]}
    # sannysoft
    try:
        await page.goto(TESTS["sannysoft"], wait_until="load", timeout=60000)
        await page.wait_for_timeout(6000)
        res["sannysoft"] = {"bad_rows": await page.evaluate(SANNY_JS)}
    except Exception as e:
        res["sannysoft"] = {"error": str(e)[:200]}
    # creepjs
    try:
        await page.goto(TESTS["creepjs"], wait_until="load", timeout=60000)
        await page.wait_for_timeout(20000)
        res["creepjs"] = parse_creep(await page.locator("body").inner_text())
        await page.screenshot(path=str(shots / "creepjs.png"), full_page=True)
    except Exception as e:
        res["creepjs"] = {"error": str(e)[:200]}
    # browserscan
    try:
        await page.goto(TESTS["browserscan"], wait_until="load", timeout=60000)
        await page.wait_for_timeout(12000)
        res["browserscan"] = parse_browserscan(await page.locator("body").inner_text())
        await page.screenshot(path=str(shots / "browserscan.png"))
    except Exception as e:
        res["browserscan"] = {"error": str(e)[:200]}
    for name in EXTRA:
        try:
            await page.goto(TESTS[name], wait_until="load", timeout=60000)
            await page.wait_for_timeout(15000)
            res[name] = {"lines": kw_lines(await page.locator("body").inner_text())}
            await page.screenshot(path=str(shots / f"{name}.png"))
        except Exception as e:
            res[name] = {"error": str(e)[:200]}
    return res


async def run_camoufox(headless, shots):
    from camoufox.async_api import AsyncCamoufox
    async with AsyncCamoufox(headless=headless, geoip=True, locale=LOCALE, humanize=True) as browser:
        page = await browser.new_page()
        return await pw_suite(page, None, shots)


async def run_patchright(headless, shots, offscreen=False):
    from patchright.async_api import async_playwright
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            user_data_dir=tempfile.mkdtemp(prefix="pr-"), channel="msedge", headless=headless,
            no_viewport=True, args=OFFSCREEN if offscreen else [])
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        try:
            return await pw_suite(page, None, shots)
        finally:
            await ctx.close()


# ---------- zendriver (CDP, no Playwright) ----------
async def run_zendriver(headless, shots, offscreen=False):
    import zendriver as zd
    browser = await zd.start(headless=headless, browser_executable_path=EDGE, lang=LOCALE,
                             browser_args=OFFSCREEN if offscreen else [])
    res = {}
    try:
        tab = await browser.get(TESTS["dabi"])
        txt = ""
        for _ in range(30):
            await tab.sleep(1)
            txt = await tab.evaluate("(document.querySelector('pre')||{}).innerText || ''")
            if txt and "isBot" in txt:
                break
        res["dabi"] = parse_dabi(txt) if txt else {"error": "no result"}

        tab = await browser.get(TESTS["sannysoft"])
        await tab.sleep(7)
        res["sannysoft"] = {"bad_rows": await tab.evaluate("(" + SANNY_JS + ")()")}

        tab = await browser.get(TESTS["creepjs"])
        await tab.sleep(22)
        res["creepjs"] = parse_creep(await tab.evaluate("document.body.innerText"))
        await tab.save_screenshot(str(shots / "creepjs.png"), full_page=True)

        tab = await browser.get(TESTS["browserscan"])
        await tab.sleep(13)
        res["browserscan"] = parse_browserscan(await tab.evaluate("document.body.innerText"))
        await tab.save_screenshot(str(shots / "browserscan.png"))
        for name in EXTRA:
            tab = await browser.get(TESTS[name])
            await tab.sleep(16)
            res[name] = {"lines": kw_lines(await tab.evaluate("document.body.innerText"))}
            await tab.save_screenshot(str(shots / f"{name}.png"))
    except Exception as e:
        res["error"] = str(e)[:300]
    finally:
        await browser.stop()
    return res


ENGINES = {"camoufox": run_camoufox, "patchright_edge": run_patchright, "zendriver_edge": run_zendriver}


def _short_error(e: Exception) -> str:
    """Exception type and first line of the message, local paths removed, so result files stay publishable."""
    first = (str(e).strip().splitlines() or [""])[0]
    first = re.sub(r"[A-Za-z]:[\\/][^\s'\"]*", "<path>", first)
    return f"{type(e).__name__}: {first[:200]}"


def main():
    engine, mode, outdir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    shots = outdir / f"{engine}-{mode}"
    shots.mkdir(parents=True, exist_ok=True)
    t = time.time()
    try:
        fn = ENGINES[engine]
        if mode == "offscreen":
            res = asyncio.run(fn(False, shots, offscreen=True))
        else:
            res = asyncio.run(fn(mode == "headless", shots))
    except Exception as e:
        res = {"fatal": _short_error(e)}
    res["_seconds"] = round(time.time() - t)
    (outdir / f"{engine}-{mode}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(engine, mode, json.dumps(res, ensure_ascii=False)[:700])


if __name__ == "__main__":
    main()
