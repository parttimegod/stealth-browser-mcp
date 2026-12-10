"""Offline unit tests for the pure logic in server.py. No browser is started."""
import asyncio
import importlib
import importlib.util
from pathlib import Path

import pytest

from stealth_browser_mcp import server


# ---------------------------------------------------------------- challenge detection
@pytest.mark.parametrize("title", [
    "Just a moment...",
    "Attention Required! | Cloudflare",
    "Access Denied",
    "Are you a robot?",
    "Robot olmadığınızı doğrulayın",
])
def test_challenge_title_is_detected(title):
    signals = server._challenge_signals(title, [], "")
    assert signals and signals[0].startswith("title: ")


@pytest.mark.parametrize("url", [
    "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/b/turnstile",
    "https://newassets.hcaptcha.com/captcha/v1/abc/static/hcaptcha.html",
    "https://www.google.com/recaptcha/api2/anchor",
    "https://client-api.arkoselabs.com/v2/frame",
    "https://geo.captcha-delivery.com/captcha/",
])
def test_challenge_frame_is_detected(url):
    signals = server._challenge_signals("Example", ["about:blank", url], "")
    assert signals == [f"challenge frame: {url[:90]}"]


def test_short_page_text_with_challenge_phrase_is_detected():
    signals = server._challenge_signals("Example", [], "Please press and hold the button")
    assert signals == ["page text: 'press and hold'"]


def test_long_page_that_mentions_captcha_is_not_flagged():
    text = "An article about how a captcha works. " * 80
    assert len(text) >= 1500
    assert server._challenge_signals("Blog", [], text) == []


def test_ordinary_page_has_no_signals():
    assert server._challenge_signals("Example Domain", ["https://example.com/"], "Example Domain. More information.") == []


@pytest.mark.parametrize("status", [403, 429, 503])
def test_blocking_status_with_empty_page_is_flagged(status):
    signals = server._challenge_signals("", [], "", status)
    assert signals == [f"HTTP {status} with a near-empty page"]


def test_blocking_status_with_real_content_is_not_flagged():
    assert server._challenge_signals("Shop", [], "x" * 2000, 503) == []


def test_ok_status_is_not_flagged():
    assert server._challenge_signals("", [], "", 200) == []


class FakeFrame:
    def __init__(self, url):
        self.url = url


class FakePage:
    def __init__(self, title="", text="", frames=(), title_error=False, eval_error=False):
        self._title, self._text = title, text
        self.frames = [FakeFrame(u) for u in frames]
        self._title_error, self._eval_error = title_error, eval_error

    async def title(self):
        if self._title_error:
            raise RuntimeError("navigating")
        return self._title

    async def evaluate(self, _script):
        if self._eval_error:
            raise RuntimeError("context destroyed")
        return self._text


def test_challenge_reads_title_frames_and_text_from_the_page():
    page = FakePage(title="Just a moment...", text="Checking your browser",
                    frames=["https://challenges.cloudflare.com/x"])
    signals = asyncio.run(server._challenge(page))
    assert len(signals) == 3


def test_challenge_survives_page_errors():
    page = FakePage(title_error=True, eval_error=True)
    assert asyncio.run(server._challenge(page, 200)) == []


def test_challenge_reads_frame_urls_before_the_page_evaluation():
    class ShiftingPage(FakePage):
        async def evaluate(self, _script):
            self.frames = []  # the challenge frame disappears while the page is evaluated
            return ""

    page = ShiftingPage(frames=["https://challenges.cloudflare.com/x"])
    signals = asyncio.run(server._challenge(page))
    assert signals == ["challenge frame: https://challenges.cloudflare.com/x"]


@pytest.mark.parametrize("channel", ["msedge", "chrome", "brave"])
def test_handoff_message_names_the_configured_browser(channel):
    msg = server._handoff_message(channel, "solve the check")
    assert msg.startswith(f"The {channel} window is now on screen")
    assert "Ask the user to: solve the check." in msg
    assert "Edge" not in msg


# ---------------------------------------------------------------- bench helper
def _load_bench():
    spec = importlib.util.spec_from_file_location(
        "engines_bench", Path(__file__).resolve().parents[1] / "bench" / "engines_bench.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_bench_error_text_has_type_and_no_paths():
    bench = _load_bench()
    err = RuntimeError("spawn failed: C:\\Users\\someone\\AppData\\x.exe not found\nsecond line")
    out = bench._short_error(err)
    assert out == "RuntimeError: spawn failed: <path> not found"
    assert "someone" not in out


# ---------------------------------------------------------------- refs, URLs, snapshots
@pytest.mark.parametrize("raw", ["e12", " e12 ", "[e12]", "ref=e12", "[ref=e12]"])
def test_clean_ref_accepts_the_forms_a_snapshot_prints(raw):
    assert server._clean_ref(raw) == "e12"


class RefPage:
    def get_by_ref(self, ref):
        return ("ref", ref)

    def locator(self, selector):
        class First:
            first = ("css", selector)
        return First


def test_locator_prefers_ref_over_selector():
    assert server._locator(RefPage(), "[ref=e3]", "#x") == ("ref", "e3")


def test_locator_falls_back_to_selector():
    assert server._locator(RefPage(), None, "#x") == ("css", "#x")


def test_locator_needs_ref_or_selector():
    with pytest.raises(server.ToolError):
        server._locator(RefPage(), None, None)


@pytest.mark.parametrize("given, expected", [
    ("example.com", "https://example.com"),
    ("example.com/a?b=1", "https://example.com/a?b=1"),
    ("http://example.com", "http://example.com"),
    ("https://example.com", "https://example.com"),
])
def test_normalize_url(given, expected):
    assert server._normalize_url(given) == expected


def test_snapshot_under_the_limit_is_unchanged():
    assert server._truncate_snapshot("abc", 3) == "abc"


def test_snapshot_over_the_limit_is_cut_and_says_how_much():
    out = server._truncate_snapshot("a" * 100, 40)
    assert out.startswith("a" * 40 + "\n")
    assert "[truncated 60 chars" in out
    assert "browser_get_text" in out


class SnapPage:
    def __init__(self, snap=None, error=None):
        self.snap, self.error = snap, error

    async def aria_snapshot(self, mode):
        assert mode == "ai"
        if self.error:
            raise self.error
        return self.snap


def test_snapshot_reports_failure_instead_of_raising():
    out = asyncio.run(server._snapshot(SnapPage(error=RuntimeError("boom")), 100))
    assert out == "(snapshot unavailable: boom)"


def test_snapshot_truncates_through_the_page_call():
    out = asyncio.run(server._snapshot(SnapPage("x" * 50), 10))
    assert "[truncated 40 chars" in out


@pytest.mark.parametrize("headless, offscreen, label", [
    (True, True, "headless"),
    (True, False, "headless"),
    (False, True, "headed, off-screen"),
    (False, False, "headed, on-screen"),
])
def test_mode_label(headless, offscreen, label):
    assert server._mode_label(headless, offscreen) == label


# ---------------------------------------------------------------- environment parsing
ENV_NAMES = ("SBM_CHANNEL", "SBM_EXECUTABLE", "SBM_OFFSCREEN", "SBM_HEADLESS", "SBM_PROFILE_DIR")


@pytest.fixture
def reload_server(monkeypatch, tmp_path):
    """Reload server.py under a controlled environment and restore it afterwards."""
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "pf"))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "pf86"))

    def load(**env):
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        return importlib.reload(server)

    yield load
    monkeypatch.undo()
    importlib.reload(server)


def test_defaults(reload_server, tmp_path):
    s = reload_server()
    assert s.CHANNEL == "msedge"
    assert s.HEADLESS is False
    assert s.OFFSCREEN is True
    assert s.EXECUTABLE is None
    assert s.PROFILE_DIR == tmp_path / "local" / "stealth-browser-mcp" / "profile"


def test_flags_are_read_from_the_environment(reload_server):
    s = reload_server(SBM_HEADLESS="1", SBM_OFFSCREEN="0", SBM_CHANNEL="chrome")
    assert (s.HEADLESS, s.OFFSCREEN, s.CHANNEL) == (True, False, "chrome")


def test_only_the_string_1_turns_a_flag_on(reload_server):
    s = reload_server(SBM_HEADLESS="true", SBM_OFFSCREEN="yes")
    assert (s.HEADLESS, s.OFFSCREEN) == (False, False)


def test_profile_dir_and_executable_overrides(reload_server, tmp_path):
    s = reload_server(SBM_PROFILE_DIR=str(tmp_path / "p"), SBM_EXECUTABLE=str(tmp_path / "chromium.exe"))
    assert s.PROFILE_DIR == tmp_path / "p"
    assert s.EXECUTABLE == str(tmp_path / "chromium.exe")


def test_brave_is_found_in_a_standard_install_folder(reload_server, tmp_path):
    exe = tmp_path / "pf" / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    s = reload_server(SBM_CHANNEL="brave")
    assert Path(s.EXECUTABLE) == exe


def test_brave_without_an_install_stops_with_a_message(reload_server):
    with pytest.raises(SystemExit) as info:
        reload_server(SBM_CHANNEL="brave")
    assert "SBM_EXECUTABLE" in str(info.value)


def test_explicit_executable_wins_over_brave_search(reload_server, tmp_path):
    s = reload_server(SBM_CHANNEL="brave", SBM_EXECUTABLE=str(tmp_path / "x.exe"))
    assert s.EXECUTABLE == str(tmp_path / "x.exe")


# ---------------------------------------------------------------- registration
def test_tool_names_match_the_documented_set():
    tools = asyncio.run(server.mcp.list_tools())
    names = {t.name for t in tools}
    assert names == {
        "browser_navigate", "browser_snapshot", "browser_get_text", "browser_click", "browser_type",
        "browser_press", "browser_select", "browser_hover", "browser_scroll", "browser_wait",
        "browser_screenshot", "browser_navigate_back", "browser_tabs", "browser_handoff",
        "browser_hide", "browser_status", "browser_close",
    }
