#!/usr/bin/env python3
"""Nasty Ingest Pit — one-click vault sync launcher (no daemons, no background cost).

Layout (always visible at bottom):
  - vault counts + last-run summary
  - log
  - footer buttons
Main actions are square buttons in a wrapping grid above the log.

Visual tone: cosmic / lewd night ops (aligned with Nasty Command Pit / Session Pit).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from update_notice import attach_tk_banner  # noqa: E402
from vault_lib import LILITH_FOLDER, VAULT as VL_VAULT  # noqa: E402

VAULT = Path(VL_VAULT)
PYTHON = sys.executable
APP_NAME = "Nasty Ingest Pit"
ICON_PATH = HERE / "icons" / "nasty-ingest-pit.png"

# ErosVault void. Log well stays #08030e. Buttons and the scrollbar are the
# same violet family as the void, a step lighter so they stay readable.
C = {
    "bg": "#07040f",
    "bg_deep": "#08030e",
    "bg_panel": "#120a1f",
    "bg_hover": "#1a1030",
    "bg_active": "#24143d",
    "border": "#2a1848",
    "text": "#f3e8ff",
    "text_muted": "#c4b5d4",
    "accent": "#7c3aed",
    "accent_hot": "#6d28d9",
    "sub": "#c4b5d4",
    "success": "#34d399",
    "warn": "#f472b6",
    "btn": "#6d28d9",
    "btn_dim": "#5b21b6",
    "btn_sync": "#850B38",
    "btn_sync_hot": "#a31248",
    "scroll_thumb": "#7c3aed",
    "scroll_thumb_hot": "#8b5cf6",
    "scroll_track": "#161024",
    "plum": "#07040f",
}
VOID = (7, 4, 15)
SUBTITLE = "X / Chat / GitHub  ·  cosmic vault pit  ·  ★ = auto-fetch  ·  no always-on watch"


def style_vertical_scrollbar(sb: tk.Scrollbar) -> None:
    """Violet thumb, a step lighter than the void. Hover lifts it once more."""
    sb.configure(
        bg=C["scroll_thumb"],
        activebackground=C["scroll_thumb_hot"],
        troughcolor=C["scroll_track"],
        highlightthickness=0,
        borderwidth=0,
        width=16,
        relief="flat",
    )


def _font_candidates(bold: bool) -> list[str]:
    """Font files for this OS. Missing files are skipped."""
    if sys.platform == "win32":
        windir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        # Arial does not contain ★. Segoe UI Symbol does, so the subtitle can use it.
        names = ("arialbd.ttf", "segoeuib.ttf", "seguisym.ttf") if bold else (
            "arial.ttf",
            "segoeui.ttf",
            "seguisym.ttf",
        )
        return [str(windir / name) for name in names]
    if sys.platform == "darwin":
        names = ("Arial Bold.ttf", "Arial.ttf") if bold else ("Arial.ttf",)
        folders = (
            Path("/System/Library/Fonts/Supplemental"),
            Path("/Library/Fonts"),
            Path.home() / "Library/Fonts",
        )
        return [str(folder / name) for folder in folders for name in names]
    if bold:
        return [
            "/usr/share/fonts/truetype/lato/Lato-Black.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    return [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]


def _supports_char(path: Path, char: str) -> bool:
    """True when the file draws char. A missing glyph uses the same box every time."""
    from PIL import ImageFont

    try:
        font = ImageFont.truetype(str(path), 32)
    except OSError:
        return False
    ink = bytes(font.getmask(char))
    if not ink or set(ink) == {0}:
        return False
    missing = bytes(font.getmask("\uffff"))
    return ink != missing


def _font(size: int, bold: bool = False, required: str = ""):
    from PIL import ImageFont

    for raw in _font_candidates(bold):
        path = Path(raw)
        if not path.is_file():
            continue
        if required and not _supports_char(path, required):
            continue
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _title_rgba(text: str):
    """Bloom the title on a transparent field. Letters stay #ff2d70."""
    from PIL import Image, ImageDraw, ImageFilter

    font = _font(30, bold=True)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    bbox = probe.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = 42
    width, height = tw + pad * 2, th + pad * 2
    origin = (pad - bbox[0], pad - bbox[1])

    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).text(origin, text, font=font, fill=255)

    def glow(radius: float, color: tuple[int, int, int], scale: float):
        alpha = mask.filter(ImageFilter.GaussianBlur(radius))
        alpha = alpha.point(lambda p: min(255, int(p * scale)))
        layer = Image.new("RGBA", (width, height), (*color, 0))
        layer.putalpha(alpha)
        return layer

    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for radius, color, scale in (
        (26, (120, 40, 210), 0.70),
        (16, (196, 40, 180), 0.75),
        (8, (255, 45, 149), 0.90),
        (3, (255, 60, 130), 0.85),
    ):
        canvas = Image.alpha_composite(canvas, glow(radius, color, scale))

    letters = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(letters).text(origin, text, font=font, fill=(255, 45, 112, 255))
    return Image.alpha_composite(canvas, letters)


def _cosmos(width: int, height: int):
    """ErosVault page: #07040f with a soft violet/pink wash that dies downward."""
    from PIL import Image, ImageDraw, ImageFilter

    base = Image.new("RGBA", (width, height), (*VOID, 255))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow)
    draw.ellipse(
        (-int(width * 0.2), -int(height * 1.2), int(width * 0.55), int(height * 1.4)),
        fill=(168, 85, 247, 48),
    )
    draw.ellipse(
        (int(width * 0.5), -int(height * 1.0), int(width * 1.25), int(height * 0.85)),
        fill=(236, 72, 153, 32),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(max(28, width // 18)))
    fade = Image.new("L", (1, height))
    fp = fade.load()
    for y in range(height):
        t = max(0.0, 1 - y / (height * 0.9))
        fp[0, y] = int(255 * t * t)
    glow.putalpha(Image.composite(glow.getchannel("A"), Image.new("L", glow.size, 0), fade.resize((width, height))))
    return Image.alpha_composite(base, glow).convert("RGB")


def _brand_mark():
    """Rounded tile plus the pit mark, with the same pink aura as the other pits."""
    from PIL import Image, ImageDraw, ImageFilter

    tile = 36
    pad = 26
    canvas = tile + pad * 2
    img = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    aura = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    draw = ImageDraw.Draw(aura)
    c = canvas // 2
    draw.ellipse((c - 32, c - 32, c + 32, c + 32), fill=(255, 45, 149, 78))
    draw.ellipse((c - 18, c - 18, c + 18, c + 18), fill=(255, 150, 205, 130))
    img = Image.alpha_composite(img, aura.filter(ImageFilter.GaussianBlur(7)))

    plate = Image.new("RGBA", (tile, tile), (0, 0, 0, 0))
    plate_draw = ImageDraw.Draw(plate)
    plate_draw.rounded_rectangle((0, 0, tile - 1, tile - 1), radius=9, fill=(12, 6, 18, 255))
    plate_draw.rounded_rectangle((1, 1, tile - 2, tile - 2), radius=8, outline=(74, 32, 88, 255))
    if ICON_PATH.is_file():
        mark = Image.open(ICON_PATH).convert("RGBA").resize((28, 28), Image.Resampling.LANCZOS)
        plate.paste(mark, ((tile - 28) // 2, (tile - 28) // 2), mark)
    img.paste(plate, (pad, pad), plate)
    return img


def build_header(width: int):
    """Header bitmap. Pit icon sits immediately left of the glowing title."""
    from PIL import Image, ImageDraw

    glow = _title_rgba(APP_NAME)
    mark = _brand_mark()
    pad = 42
    tile = 36
    gap = 10
    text_w = glow.width - pad * 2
    text_h = glow.height - pad * 2
    aura = (mark.width - tile) // 2
    sub_font = _font(12, bold=False, required="★")
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    sub_box = probe.textbbox((0, 0), SUBTITLE, font=sub_font)
    sub_h = sub_box[3] - sub_box[1]
    top = 4
    width = max(width, 320)
    band_h = max(glow.height, mark.height)
    height = top + band_h + 2 + sub_h + 12
    base = _cosmos(width, height).convert("RGBA")
    group_w = tile + gap + text_w
    group_left = max(aura + 4, (width - group_w) // 2)
    letters_left = group_left + tile + gap
    glow_x = letters_left - pad
    glow_y = top + (band_h - glow.height) // 2
    letter_cy = glow_y + pad + text_h / 2
    mark_y = int(letter_cy - mark.height / 2)
    base.paste(glow, (glow_x, glow_y), glow)
    base.paste(mark, (group_left - aura, mark_y), mark)
    draw = ImageDraw.Draw(base)
    sub_w = sub_box[2] - sub_box[0]
    sub_x = max(8, (width - sub_w) // 2)
    sub_y = top + band_h + 2 - sub_box[1]
    draw.text((sub_x, sub_y), SUBTITLE, font=sub_font, fill=(196, 181, 212, 255))
    draw.line((0, height - 1, width, height - 1), fill=(0x28, 0x1B, 0x3A, 255))
    return base.convert("RGB")


def render_header(width: int) -> tk.PhotoImage:
    import base64
    import io

    buf = io.BytesIO()
    build_header(width).save(buf, format="PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()).decode("ascii"))


# ★ marks a full auto-fetch. Every action uses the same violet.
ACTIONS = [
    ("★ Full X\nBookmarks\nSync", ["x_sync_bookmarks.py"]),
    ("Unbookmark", ["x_sync_bookmarks.py", "--unbookmark-only"]),
    ("★ Chat\nSessions", ["chat_sync_sessions.py"]),
    ("★ Project\nFiles", ["grok_project_files_sync.py"]),
    ("★ GitHub\nRepos + Stars", ["github_sync.py"]),
    ("GitHub\nRepos", ["github_sync.py", "--repos"]),
    ("GitHub\nStars", ["github_sync.py", "--stars"]),
    ("★ Sync All", ["hub_auto_sync.py"]),
    ("X Drop", ["x_bookmark.py", "--process-drop"]),
    ("Chat Drop", ["chat_save.py", "--process-drop"]),
    ("X + Chat\nDrop", ["hub_process_all.py"]),
    ("Sessions\nOverview", ["export_all_sessions_canvas.py", "--lilith"]),
]
ACTION_CELL = 108

SUMMARY_RE = re.compile(
    r"SUMMARY kind=(?P<kind>\w+)\s+added=(?P<added>\d+)\s+skipped=(?P<skipped>\d+)"
    r"(?:\s+failed=(?P<failed>\d+))?"
    r"(?:\s+vault_notes=(?P<vault>\d+))?"
    r"(?:\s+candidates=(?P<candidates>\d+))?"
    r"(?:\s+fetched=(?P<fetched>\d+))?"
    r"(?:\s+repos=(?P<repos>\d+))?"
    r"(?:\s+stars=(?P<stars>\d+))?",
)
DONE_RE = re.compile(
    r"DONE(?: kind=(?P<kind>\w+))? added=(?P<added>\d+) skipped(?:_seen)?=(?P<skipped>\d+)"
    r"(?:\s+failed=(?P<failed>\d+))?"
)


def vault_counts() -> dict[str, int]:
    def md_count(folder: str) -> int:
        p = VAULT / folder
        if not p.is_dir():
            return 0
        return sum(1 for f in p.rglob("*.md") if f.name != "README.md" and "_drop" not in f.parts)

    def github_lists() -> int:
        p = VAULT / "GitHub"
        if not p.is_dir():
            return 0
        return sum(1 for name in ("Repositories.md", "Stars.md") if (p / name).is_file())

    return {
        "x": md_count("X_Bookmarks"),
        "chat": md_count(LILITH_FOLDER),
        "github": github_lists(),
    }


class Launcher(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("760x800")
        self.minsize(640, 680)
        self.configure(bg=C["bg"])
        self._busy = False
        self._icon_img = None
        self._set_icon()
        attach_tk_banner(
            self,
            version="1.0.0",
            repo="CrimsonLabDev/nasty-ingest-pit",
            slug="nasty-ingest-pit",
        )

        # ============================================================
        # Pack BOTTOM first so log + counts never disappear under buttons
        # ============================================================

        # --- footer (bottom-most) ---
        foot = tk.Frame(self, bg=C["bg"])
        foot.pack(side="bottom", fill="x", padx=12, pady=(4, 10))
        for text, cmd, side, padx in (
            ("Refresh counts", self.refresh_counts, "left", 0),
            ("Open folder", self.open_vault, "left", 6),
            ("Clear log", self.clear_log, "left", 0),
            ("Close", self.destroy, "right", 0),
        ):
            tk.Button(
                foot,
                text=text,
                command=cmd,
                bg=C["bg_active"],
                fg=C["text"],
                activebackground=C["accent_hot"],
                activeforeground=C["text"],
                relief="flat",
                padx=8,
                pady=4,
                cursor="hand2",
            ).pack(side=side, padx=padx)

        # --- counts bar (always above footer) ---
        self.counts_var = tk.StringVar()
        self.last_var = tk.StringVar(value="Last run: none yet")
        counts_frame = tk.Frame(self, bg=C["bg_panel"], padx=10, pady=8)
        counts_frame.pack(side="bottom", fill="x", padx=12, pady=(0, 4))
        tk.Label(
            counts_frame,
            text="Counts",
            font=("Sans", 8),
            fg=C["text_muted"],
            bg=C["bg_panel"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            counts_frame,
            textvariable=self.counts_var,
            font=("Sans", 11, "bold"),
            fg=C["text"],
            bg=C["bg_panel"],
            anchor="w",
            justify="left",
        ).pack(fill="x")
        tk.Label(
            counts_frame,
            textvariable=self.last_var,
            font=("Monospace", 9),
            fg=C["success"],
            bg=C["bg_panel"],
            anchor="w",
            justify="left",
            wraplength=600,
        ).pack(fill="x", pady=(4, 0))
        self.refresh_counts()

        # --- log (fills remaining space above counts) ---
        log_wrap = tk.Frame(self, bg=C["bg"])
        log_wrap.pack(side="bottom", fill="both", expand=True, padx=12, pady=(4, 6))
        tk.Label(
            log_wrap,
            text="Log",
            font=("Sans", 9),
            fg=C["text_muted"],
            bg=C["bg"],
            anchor="w",
        ).pack(fill="x")
        self.log = scrolledtext.ScrolledText(
            log_wrap,
            height=12,
            font=("Monospace", 9),
            bg=C["bg_deep"],
            fg=C["text"],
            insertbackground="#ff2d95",
            selectbackground=C["bg_active"],
            selectforeground=C["text"],
            relief="flat",
        )
        self.log.pack(fill="both", expand=True, pady=(2, 0))
        style_vertical_scrollbar(self.log.vbar)
        self._append(
            f"{APP_NAME}\nVault: {VAULT}\nScripts: {HERE}\n"
            "Ready. The Counts bar and this log stay visible.\n"
        )

        # ============================================================
        # Top: header + scrollable buttons
        # ============================================================
        top = tk.Frame(self, bg=C["plum"])
        top.pack(side="top", fill="x")

        self._header_label = tk.Label(
            top,
            bg=C["plum"],
            borderwidth=0,
            highlightthickness=0,
        )
        self._header_label.pack(fill="x")
        self._header_width = 0
        self._header_img = None

        def _paint_header(event: tk.Event | None = None) -> None:
            width = top.winfo_width() if event is None else event.width
            if width < 2 or abs(width - self._header_width) < 2:
                return
            try:
                image = render_header(width)
            except Exception:
                if self._header_img is None:
                    self._header_label.configure(
                        text=f"{APP_NAME}\n{SUBTITLE}",
                        fg=C["text"],
                        font=("Sans", 12, "bold"),
                        justify="center",
                    )
                return
            self._header_width = width
            self._header_img = image
            self._header_label.configure(image=image)

        top.bind("<Configure>", _paint_header)

        # Square action grid. Wider window = more columns; narrower = more rows.
        btn_canvas = tk.Canvas(
            top,
            height=ACTION_CELL * 3 + 36,
            bg=C["plum"],
            highlightthickness=0,
            borderwidth=0,
        )
        btn_scroll = tk.Scrollbar(
            top,
            orient="vertical",
            command=btn_canvas.yview,
        )
        style_vertical_scrollbar(btn_scroll)
        btn_inner = tk.Frame(btn_canvas, bg=C["plum"])
        btn_win = btn_canvas.create_window((0, 0), window=btn_inner, anchor="nw")
        btn_canvas.configure(yscrollcommand=btn_scroll.set)

        self._action_buttons: list[tk.Frame] = []
        self._btn_cols = 0
        for label, args in ACTIONS:
            sync_all = args[0] == "hub_auto_sync.py"
            color = C["btn_sync"] if sync_all else C["btn_dim"]
            holder = tk.Frame(
                btn_inner,
                width=ACTION_CELL,
                height=ACTION_CELL,
                bg=color,
                highlightthickness=0,
            )
            holder.pack_propagate(False)
            tk.Button(
                holder,
                text=label,
                font=("Sans", 10, "bold"),
                fg=C["text"],
                bg=color,
                activebackground=C["btn_sync_hot"] if sync_all else C["accent"],
                activeforeground=C["text"],
                relief="flat",
                wraplength=ACTION_CELL - 22,
                justify="center",
                cursor="hand2",
                command=lambda a=args, l=label: self.run_action(l, a),
            ).pack(fill="both", expand=True)
            self._action_buttons.append(holder)

        def _relayout(width: int) -> None:
            gap = 8
            cols = max(1, width // (ACTION_CELL + gap))
            if cols == self._btn_cols:
                btn_canvas.configure(scrollregion=btn_canvas.bbox("all"))
                return
            self._btn_cols = cols
            for index, holder in enumerate(self._action_buttons):
                holder.grid(
                    row=index // cols,
                    column=index % cols,
                    padx=gap // 2,
                    pady=gap // 2,
                )
            btn_inner.update_idletasks()
            btn_canvas.configure(scrollregion=btn_canvas.bbox("all"))

        def _on_canvas_configure(event: tk.Event) -> None:
            btn_canvas.itemconfigure(btn_win, width=event.width)
            _relayout(event.width)

        btn_canvas.bind("<Configure>", _on_canvas_configure)
        btn_inner.bind(
            "<Configure>",
            lambda _e: btn_canvas.configure(scrollregion=btn_canvas.bbox("all")),
        )

        btn_scroll.pack(side="right", fill="y", padx=(0, 12))
        btn_canvas.pack(side="left", fill="x", expand=True, padx=(12, 0))

        def _wheel(event: tk.Event) -> None:
            # Linux: Button-4/5; Windows/mac: delta
            if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
                btn_canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5 or getattr(event, "delta", 0) < 0:
                btn_canvas.yview_scroll(1, "units")

        btn_canvas.bind_all("<MouseWheel>", _wheel)
        btn_canvas.bind_all("<Button-4>", _wheel)
        btn_canvas.bind_all("<Button-5>", _wheel)

    def _set_icon(self) -> None:
        """Window icon (PNG). Fail soft if missing or unsupported."""
        if not ICON_PATH.is_file():
            return
        try:
            # PhotoImage supports PNG on modern Tk
            self._icon_img = tk.PhotoImage(file=str(ICON_PATH))
            self.iconphoto(True, self._icon_img)
        except tk.TclError:
            try:
                from PIL import Image, ImageTk  # type: ignore

                pil = Image.open(ICON_PATH).convert("RGBA").resize((64, 64))
                self._icon_img = ImageTk.PhotoImage(pil)
                self.iconphoto(True, self._icon_img)
            except Exception:
                pass

    def refresh_counts(self) -> None:
        c = vault_counts()
        self.counts_var.set(
            f"In vault  X: {c['x']}   Chat: {c['chat']}   "
            f"GitHub lists: {c['github']}/2"
        )

    def clear_log(self) -> None:
        self.log.delete("1.0", "end")
        self._append("Log cleared.\n")

    def _append(self, text: str) -> None:
        self.log.insert("end", text)
        self.log.see("end")

    def open_vault(self) -> None:
        try:
            open_folder(VAULT)
        except OSError as exc:
            messagebox.showerror("Error", f"Could not open the folder:\n{exc}")

    def run_action(self, label: str, args: list[str]) -> None:
        if self._busy:
            messagebox.showinfo("Busy", "Another job is still running. Wait until it finishes.")
            return
        script = HERE / args[0]
        if not script.is_file():
            messagebox.showerror("Error", f"Not found:\n{script}")
            return
        self._busy = True
        self.last_var.set(f"Running: {label} …")
        self._append(f"\n--- {label} ---\n$ {' '.join([PYTHON, str(script), *args[1:]])}\n")
        threading.Thread(target=self._worker, args=(label, args), daemon=True).start()

    def _worker(self, label: str, args: list[str]) -> None:
        cmd = [PYTHON, str(HERE / args[0]), *args[1:]]
        timeout = 900 if any(
            x in args[0] for x in ("x_sync", "hub_auto", "github_sync", "grok_project", "chat_sync")
        ) else 300
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(HERE),
                capture_output=True,
                text=True,
                env={**os.environ, "OBSIDIAN_VAULT": str(VAULT), "PYTHONPATH": str(HERE)},
                timeout=timeout,
            )
            out = (proc.stdout or "") + (proc.stderr or "")
            if not out.strip():
                out = f"(exit {proc.returncode}, no output)\n"
            self.after(0, lambda: self._done(label, proc.returncode, out))
        except subprocess.TimeoutExpired:
            self.after(0, lambda: self._done(label, -1, f"TIMEOUT ({timeout}s)\n"))
        except Exception as e:
            self.after(0, lambda: self._done(label, -1, f"{type(e).__name__}: {e}\n"))

    def _parse_summaries(self, out: str) -> list[str]:
        lines: list[str] = []
        for m in SUMMARY_RE.finditer(out):
            d = m.groupdict()
            kind = d.get("kind") or "?"
            parts = [f"{kind}: +{d['added']} (skip {d['skipped']})"]
            if d.get("failed") and d["failed"] != "0":
                parts.append(f"fail {d['failed']}")
            if d.get("fetched"):
                parts.append(f"fetched {d['fetched']}")
            if d.get("candidates"):
                parts.append(f"candidates {d['candidates']}")
            if d.get("repos"):
                parts.append(f"repos {d['repos']}")
            if d.get("stars"):
                parts.append(f"stars {d['stars']}")
            if d.get("vault"):
                parts.append(f"in vault {d['vault']}")
            lines.append(" · ".join(parts))
        if not lines:
            for m in DONE_RE.finditer(out):
                d = m.groupdict()
                kind = d.get("kind") or "run"
                lines.append(f"{kind}: +{d['added']} (skip {d['skipped']})")
        return lines

    def _done(self, label: str, code: int, out: str) -> None:
        self._busy = False
        lines = out.splitlines()
        if len(lines) > 80:
            head = "\n".join(lines[:15])
            tail = "\n".join(lines[-40:])
            self._append(f"{head}\n… ({len(lines) - 55} lines omitted) …\n{tail}\n")
        else:
            self._append(out if out.endswith("\n") else out + "\n")

        summaries = self._parse_summaries(out)
        self.refresh_counts()
        status = "OK" if code == 0 else f"failed (code {code})"
        if summaries:
            summary_text = "  |  ".join(summaries)
            self.last_var.set(f"Last [{status}] {label}\n{summary_text}")
            self._append(f"→ counts: {summary_text}\n")
        else:
            self.last_var.set(f"Last [{status}] {label}")
        self._append(f"→ {label}: {status}\n")
        self._append(f"→ Vault total: {self.counts_var.get()}\n")
        if code != 0:
            messagebox.showwarning(
                "Finished (with errors)",
                f"{label}\nExit code: {code}\nCheck the Counts bar and log below.",
            )


def open_folder(path: Path) -> None:
    """Open a folder in Explorer, Finder, or the Linux file manager."""
    target = str(path)
    if sys.platform == "win32":
        startfile = getattr(os, "startfile", None)
        if startfile is None:
            raise OSError("os.startfile is missing")
        startfile(target)
        return
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, target], start_new_session=True)


def needs_graphical_session() -> bool:
    """Windows Tk does not use DISPLAY. Elsewhere, no display means use the terminal."""
    if sys.platform == "win32":
        return False
    return not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY")


def main() -> None:
    if needs_graphical_session():
        print("No display — use scripts from terminal.", file=sys.stderr)
        sys.exit(2)
    app = Launcher()
    app.mainloop()


if __name__ == "__main__":
    main()
