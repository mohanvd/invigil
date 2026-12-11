"""Build the dashboard and serve it locally over http.

The hosted dashboard is HTTPS, and a browser blocks a plain ws:// connection
from an HTTPS page, so the hosted demo cannot reach ws://<laptop>:9001. The
launcher serves its own build over http on localhost instead.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

from invigil import ROOT

DASHBOARD = ROOT / "dashboard"
DIST = DASHBOARD / "dist"
PORT = 8080
SOURCES = ("src", "public", "index.html", "package.json", "pnpm-lock.yaml", "vite.config.ts", "tsconfig.app.json")
# Files outside dashboard/ that the build bundles: the How it works text.
EXTRA_SOURCES = (ROOT / "docs" / "site-text.md",)


def newest_source(base: Path = DASHBOARD) -> float:
    newest = 0.0
    for name in SOURCES:
        path = base / name
        if path.is_dir():
            for f in path.rglob("*"):
                if f.is_file():
                    newest = max(newest, f.stat().st_mtime)
        elif path.exists():
            newest = max(newest, path.stat().st_mtime)
    if base == DASHBOARD:
        for path in EXTRA_SOURCES:
            if path.exists():
                newest = max(newest, path.stat().st_mtime)
    return newest


def needs_build(base: Path = DASHBOARD) -> bool:
    index = base / "dist" / "index.html"
    return not index.exists() or index.stat().st_mtime < newest_source(base)


def needs_install(base: Path = DASHBOARD) -> bool:
    return not (base / "node_modules").is_dir()


def pnpm() -> list[str] | None:
    for name in ("pnpm", "corepack"):
        found = shutil.which(name)
        if found:
            return [found] if name == "pnpm" else [found, "pnpm"]
    return None


def build_env() -> dict:
    # A local build is never the demo-only public site.
    env = dict(os.environ)
    env.pop("VITE_DEMO_ONLY", None)
    return env


def run_pnpm(args: list[str]) -> int:
    cmd = pnpm()
    if cmd is None:
        print("pnpm is not installed. Install Node.js 24, then run: corepack enable")
        return 1
    return subprocess.run([*cmd, *args], cwd=DASHBOARD, env=build_env()).returncode


def serve_cmd(port: int = PORT) -> list[str]:
    return [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1", "--directory", str(DIST)]


def live_url(port: int, broker_url: str, username: str) -> str:
    """The page that opens the dashboard in Live mode.

    The password is never put in the URL. The dashboard asks for it once per tab.
    """
    query = urlencode({"source": "live", "broker": broker_url, "user": username})
    return f"http://127.0.0.1:{port}/?{query}#/live"


def demo_url(port: int, page: str = "live") -> str:
    """The page that opens the dashboard with Demo data, generated in the browser."""
    return f"http://127.0.0.1:{port}/?{urlencode({'source': 'demo'})}#/{page}"


BROWSERS = (
    ("ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe"),
    ("ProgramFiles", "Microsoft/Edge/Application/msedge.exe"),
    ("ProgramFiles", "Google/Chrome/Application/chrome.exe"),
    ("ProgramFiles(x86)", "Google/Chrome/Application/chrome.exe"),
    ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
)


def find_browser() -> Path | None:
    """Edge or Chrome on Windows, or chrome / chromium on the PATH elsewhere."""
    for var, rel in BROWSERS:
        base = os.environ.get(var)
        if base and (Path(base) / rel).is_file():
            return Path(base) / rel
    for name in ("msedge", "google-chrome", "chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def fullscreen_cmd(browser: Path, url: str, profile: Path) -> list[str]:
    """A new browser window, full screen, for the projector. F11 leaves full screen.

    Its own profile makes the flags work even when the browser is already open,
    and keeps the projector window apart from the user's own tabs.
    """
    return [str(browser), f"--user-data-dir={profile}", "--no-first-run", "--start-fullscreen", "--new-window", url]


def open_fullscreen(url: str, profile: Path) -> str:
    """Open url full screen if Edge or Chrome is found, else in the default browser."""
    import webbrowser

    browser = find_browser()
    if browser is not None:
        try:
            subprocess.Popen(fullscreen_cmd(browser, url, profile), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Opened full screen in {browser.stem}. F11 leaves full screen."
        except OSError:
            pass
    webbrowser.open(url)
    return "Opened in the default browser. Press F11 for full screen."
