"""Open the MCP's own browser profile on screen so you can sign in to sites yourself.

    python -m stealth_browser_mcp.login [url ...]      (close the window when you are done)

Sign-ins must happen in this automated browser: Brave and Chrome encrypt cookies and saved
passwords with app-bound encryption, which a copied or automated profile cannot read, but
sessions created here are stored in a form the MCP can reuse. Stop the MCP first (browser_close),
because one profile cannot be open twice.
"""
import asyncio
import sys

from patchright.async_api import async_playwright

from .server import CHANNEL, EXECUTABLE, ON_SCREEN, PROFILE_DIR, WIN_H, WIN_W


async def main(urls: list[str]) -> None:
    launch = dict(headless=False, no_viewport=True,
                  args=[f"--window-size={WIN_W},{WIN_H}", f"--window-position={ON_SCREEN[0]},{ON_SCREEN[1]}"])
    if EXECUTABLE:
        launch["executable_path"] = EXECUTABLE
    elif CHANNEL != "chromium":
        launch["channel"] = CHANNEL
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        ctx = await pw.chromium.launch_persistent_context(str(PROFILE_DIR), **launch)
        closed = asyncio.Event()
        ctx.on("close", lambda *_: closed.set())
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        for i, url in enumerate(urls):
            tab = page if i == 0 else await ctx.new_page()
            await tab.goto(url if "://" in url else "https://" + url)
        print(f"Sign in to the sites you need, then close the browser window.\nProfile: {PROFILE_DIR}")
        await closed.wait()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
