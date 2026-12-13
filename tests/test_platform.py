"""OS paths and the display gate. Does not open a window or read Firefox."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import chat_sync_lilith_web as chat_sync
import hub_launcher


class DisplayTests(unittest.TestCase):
    def test_windows_does_not_need_display(self) -> None:
        with mock.patch.object(hub_launcher.sys, "platform", "win32"):
            self.assertFalse(hub_launcher.needs_graphical_session())

    def test_linux_without_display_stops(self) -> None:
        with mock.patch.object(hub_launcher.sys, "platform", "linux"):
            with mock.patch.dict(os.environ, {"DISPLAY": "", "WAYLAND_DISPLAY": ""}):
                self.assertTrue(hub_launcher.needs_graphical_session())

    def test_linux_with_display_continues(self) -> None:
        with mock.patch.object(hub_launcher.sys, "platform", "linux"):
            with mock.patch.dict(os.environ, {"DISPLAY": ":1"}, clear=False):
                os.environ.pop("WAYLAND_DISPLAY", None)
                self.assertFalse(hub_launcher.needs_graphical_session())


class PathTests(unittest.TestCase):
    def test_firefox_roots_include_each_os(self) -> None:
        roots = [str(path).replace("\\", "/") for path in chat_sync._firefox_roots()]
        blob = "\n".join(roots)
        self.assertIn(".mozilla/firefox", blob)
        self.assertIn("Library/Application Support/Firefox/Profiles", blob)
        self.assertTrue(any("Mozilla" in root and "Firefox" in root for root in roots))

    def test_windows_font(self) -> None:
        with mock.patch.object(hub_launcher.sys, "platform", "win32"):
            with mock.patch.dict(os.environ, {"WINDIR": r"C:\Windows"}):
                fonts = hub_launcher._font_candidates(False)
        self.assertEqual(fonts, [str(Path(r"C:\Windows") / "Fonts" / "arial.ttf")])

    def test_macos_font(self) -> None:
        with mock.patch.object(hub_launcher.sys, "platform", "darwin"):
            fonts = hub_launcher._font_candidates(False)
        self.assertTrue(any(font.endswith("Arial.ttf") for font in fonts))

    def test_cookie_copy_uses_the_system_temp_dir(self) -> None:
        path = chat_sync._cookie_temp(Path("/profiles/abc/cookies.sqlite"))
        self.assertEqual(path.parent, Path(tempfile.gettempdir()))
        self.assertIn("abc", path.name)


if __name__ == "__main__":
    unittest.main()
