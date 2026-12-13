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
        root = Path(r"C:\Windows") / "Fonts"
        self.assertEqual(
            fonts,
            [str(root / "arial.ttf"), str(root / "segoeui.ttf"), str(root / "seguisym.ttf")],
        )

    def test_subtitle_skips_a_windows_font_without_the_star(self) -> None:
        def supports(path: Path, char: str) -> bool:
            return path.name == "seguisym.ttf" and char == "★"

        def truetype(path: str, size: int) -> tuple[str, int]:
            return (Path(path).name, size)

        with mock.patch.object(hub_launcher.sys, "platform", "win32"):
            with mock.patch.dict(os.environ, {"WINDIR": r"C:\Windows"}):
                with mock.patch.object(hub_launcher, "_supports_char", side_effect=supports):
                    with mock.patch.object(Path, "is_file", return_value=True):
                        with mock.patch("PIL.ImageFont.truetype", truetype):
                            chosen = hub_launcher._font(12, required="★")
        self.assertEqual(chosen, ("seguisym.ttf", 12))

    def test_dejavu_draws_the_star(self) -> None:
        path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
        if not path.is_file():
            self.skipTest("DejaVu Sans is not installed")
        self.assertTrue(hub_launcher._supports_char(path, "★"))

    def test_macos_font(self) -> None:
        with mock.patch.object(hub_launcher.sys, "platform", "darwin"):
            fonts = hub_launcher._font_candidates(False)
        self.assertTrue(any(font.endswith("Arial.ttf") for font in fonts))

    def test_windows_opens_the_folder_with_the_shell(self) -> None:
        with mock.patch.object(hub_launcher.sys, "platform", "win32"):
            with mock.patch.object(hub_launcher.os, "startfile", create=True) as start:
                hub_launcher.open_folder(Path(r"C:\Check\vault"))
        start.assert_called_once_with(r"C:\Check\vault")

    def test_macos_opens_the_folder_with_open(self) -> None:
        folder = Path("/Users/viora/vault")
        with mock.patch.object(hub_launcher.sys, "platform", "darwin"):
            with mock.patch.object(hub_launcher.subprocess, "Popen") as popen:
                hub_launcher.open_folder(folder)
        popen.assert_called_once_with(["open", str(folder)], start_new_session=True)

    def test_linux_opens_the_folder_with_xdg_open(self) -> None:
        folder = Path("/home/viora/vault")
        with mock.patch.object(hub_launcher.sys, "platform", "linux"):
            with mock.patch.object(hub_launcher.subprocess, "Popen") as popen:
                hub_launcher.open_folder(folder)
        popen.assert_called_once_with(
            ["xdg-open", str(folder)], start_new_session=True
        )

    def test_cookie_copy_uses_the_system_temp_dir(self) -> None:
        path = chat_sync._cookie_temp(Path("/profiles/abc/cookies.sqlite"))
        self.assertEqual(path.parent, Path(tempfile.gettempdir()))
        self.assertIn("abc", path.name)


if __name__ == "__main__":
    unittest.main()
