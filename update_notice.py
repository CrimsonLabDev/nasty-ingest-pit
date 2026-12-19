"""Compare a running app with the latest public GitHub release.

The check fails closed: no release, a bad URL, or a network error means no banner.
"""

from __future__ import annotations

import json
import re
import threading
import urllib.request
from pathlib import Path


def parse_version(text: str) -> tuple[int, int, int]:
    nums = [int(part) for part in re.findall(r"\d+", text or "")][:3]
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def is_newer(remote: str, local: str) -> bool:
    return parse_version(remote) > parse_version(local)


def github_release_url(repo: str, url: str) -> bool:
    return url.startswith(f"https://github.com/{repo}/releases/")


def latest_release(repo: str, *, timeout: float = 4.0) -> dict | None:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": repo.rsplit("/", 1)[-1],
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    version = str(payload.get("tag_name") or "")
    url = str(payload.get("html_url") or "")
    if not version or not github_release_url(repo, url):
        return None
    return {"version": version, "url": url}


def update_status(version: str, repo: str) -> dict:
    found = latest_release(repo)
    if not found or not is_newer(found["version"], version):
        return {"update": False}
    url = str(found["url"])
    if not github_release_url(repo, url):
        return {"update": False}
    return {"update": True, "version": str(found["version"]), "url": url}


def attach_tk_banner(root, *, version: str, repo: str, slug: str) -> None:
    """Show the Open WebUI-style notice on a Tk window. Packs only when newer."""
    import tkinter as tk

    dismissed_file = Path.home() / ".local" / "state" / slug / "update-dismissed"

    def already_dismissed(remote: str) -> bool:
        try:
            return dismissed_file.read_text(encoding="utf-8").strip() == remote
        except OSError:
            return False

    def show(info: dict) -> None:
        remote = str(info["version"])
        url = str(info["url"])
        if already_dismissed(remote) or not github_release_url(repo, url):
            return
        frame = tk.Frame(root, bg="#1a2744")
        message = tk.Label(
            frame,
            text=f"A new version ({remote}) is now available.",
            bg="#1a2744",
            fg="#e8eefc",
            font=("TkDefaultFont", 10),
        )
        link = tk.Label(
            frame,
            text="Update",
            bg="#1a2744",
            fg="#8eb6ff",
            cursor="hand2",
            font=("TkDefaultFont", 10, "underline"),
        )
        rest = tk.Label(
            frame,
            text="for the latest features and improvements.",
            bg="#1a2744",
            fg="#e8eefc",
            font=("TkDefaultFont", 10),
        )
        close = tk.Button(
            frame,
            text="×",
            bg="#1a2744",
            fg="#e8eefc",
            activebackground="#1a2744",
            activeforeground="#ffffff",
            relief="flat",
            borderwidth=0,
            command=lambda: _dismiss(frame, remote),
        )

        def open_release(_event=None):
            import webbrowser

            webbrowser.open(url)

        link.bind("<Button-1>", open_release)
        message.pack(side="left", padx=(12, 4), pady=10)
        link.pack(side="left", pady=10)
        rest.pack(side="left", padx=(4, 8), pady=10)
        close.pack(side="right", padx=(0, 8))
        frame.pack(side="bottom", fill="x", padx=16, pady=8)

    def _dismiss(frame, remote: str) -> None:
        try:
            dismissed_file.parent.mkdir(parents=True, exist_ok=True)
            dismissed_file.write_text(remote + "\n", encoding="utf-8")
        except OSError:
            pass
        frame.pack_forget()

    def worker() -> None:
        info = update_status(version, repo)
        if info.get("update"):
            root.after(0, lambda: show(info))

    threading.Thread(target=worker, name=f"{slug}-update", daemon=True).start()
