#!/usr/bin/env python3
"""Generate the profile hero SVGs.

The pictures are self-contained: a subset of JetBrains Mono is embedded, and
motion is CSS keyframes. The first keyframe of every animation matches the
static paint, so a renderer that freezes images still shows the resolved
name, a full torus, and the full terminal.

Run from the repo root:

    python3 scripts/generate_profile_assets.py
"""

from __future__ import annotations

import base64
import math
import random
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
FONT_SRC = Path("/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf")

WIDTH = 960
FRAMES = 28
DONUT_W = 80
DONUT_H = 22
DONUT_SIZE = 10
DONUT_LEAD = 11
CYCLE = 5.6  # seconds per torus revolution and name-decode loop
NAME_Y = 86
ROLE_Y = 116
DONUT_Y = 148
PANEL_TOP = DONUT_Y + (DONUT_H - 1) * DONUT_LEAD + 28
PANEL_H = 184
HEIGHT = PANEL_TOP + PANEL_H + 22

DONUT_CHARS = ".,-~:;=!*#$@"
NOISE = "01#$%*+/\\@?"
NAME = "IJ03L"

THEMES = {
    "dark": {
        "bg": "#050806",
        "bg2": "#0a120c",
        "fg": "#39FF14",
        "mid": "#1f8a38",
        "dim": "#8fbf9a",
        "dimmer": "#6ea57c",
        "line": "#39FF14",
        "line_opacity": "0.35",
        "scan": "#000000",
        "scan_opacity": "0.28",
        "glow": "#39FF14",
        "panel": "#07110b",
    },
    "light": {
        "bg": "#f4f7f2",
        "bg2": "#e7f0e6",
        "fg": "#0d5c22",
        "mid": "#1c7a38",
        "dim": "#245c34",
        "dimmer": "#3d6b4a",
        "line": "#0d5c22",
        "line_opacity": "0.28",
        "scan": "#0d5c22",
        "scan_opacity": "0.06",
        "glow": "#1c7a38",
        "panel": "#ffffff",
    },
}


def subset_font() -> str:
    """Return a base64 TTF subset covering the glyphs these SVGs draw."""
    text = set(DONUT_CHARS + NOISE + NAME)
    text.update(
        "SYS/PROFILE ONLINE FOUNDER @ UPRAIL SECURITY RESEARCHER ROBOTICS"
        "ij03l@uprail:~$ whoami cat uprail.txt STATUS: LIVE identity-based "
        "payments for everyone .world archive exhibot craly jence fluffypoly "
        "crixen ·—-"
    )
    # Keep the ASCII block so spacing and punctuation stay reliable.
    text.update(chr(c) for c in range(32, 127))
    payload = "".join(sorted(text))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "subset.ttf"
        subprocess.check_call(
            [
                "python3",
                "-m",
                "fontTools.subset",
                str(FONT_SRC),
                f"--text={payload}",
                f"--output-file={out}",
                "--layout-features=",
                "--no-hinting",
                "--desubroutinize",
                "--name-IDs=*",
            ]
        )
        return base64.b64encode(out.read_bytes()).decode("ascii")


def render_donut(angle_a: float, angle_b: float) -> list[str]:
    """donut.c, on the original 80×22 character grid so the hole stays open."""
    output = [" "] * (DONUT_W * DONUT_H)
    zbuf = [0.0] * (DONUT_W * DONUT_H)
    cos_a, sin_a = math.cos(angle_a), math.sin(angle_a)
    cos_b, sin_b = math.cos(angle_b), math.sin(angle_b)
    j = 0.0
    two_pi = math.tau
    while j < two_pi:
        cos_j, sin_j = math.cos(j), math.sin(j)
        i = 0.0
        while i < two_pi:
            cos_i, sin_i = math.cos(i), math.sin(i)
            h = cos_j + 2.0
            denom = sin_i * h * sin_a + sin_j * cos_a + 5.0
            if abs(denom) < 1e-6:
                i += 0.02
                continue
            depth = 1.0 / denom
            t = sin_i * h * cos_a - sin_j * sin_a
            x = int(40 + 30 * depth * (cos_i * h * cos_b - t * sin_b))
            y = int(12 + 15 * depth * (cos_i * h * sin_b + t * cos_b))
            if 0 < y < DONUT_H and 0 < x < DONUT_W:
                idx = x + DONUT_W * y
                if depth > zbuf[idx]:
                    zbuf[idx] = depth
                    normal = int(
                        8
                        * (
                            (sin_j * sin_a - sin_i * cos_j * cos_a) * cos_b
                            - sin_i * cos_j * sin_a
                            - sin_j * cos_a
                            - cos_i * cos_j * sin_b
                        )
                    )
                    output[idx] = DONUT_CHARS[max(normal, 0)]
            i += 0.02
        j += 0.07
    return ["".join(output[y * DONUT_W : (y + 1) * DONUT_W]) for y in range(DONUT_H)]


def hole_score(frame: list[str]) -> int:
    """Prefer a torus with an enclosed hole over an edge-on sliver."""
    height = len(frame)
    width = len(frame[0])
    solid = [[frame[y][x] != " " for x in range(width)] for y in range(height)]
    seen = [[False] * width for _ in range(height)]
    stack = [(x, 0) for x in range(width)] + [(x, height - 1) for x in range(width)]
    stack += [(0, y) for y in range(height)] + [(width - 1, y) for y in range(height)]
    while stack:
        x, y = stack.pop()
        if not (0 <= x < width and 0 <= y < height) or seen[y][x] or solid[y][x]:
            continue
        seen[y][x] = True
        stack.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    enclosed = sum(
        1
        for y in range(height)
        for x in range(width)
        if not solid[y][x] and not seen[y][x]
    )
    filled = sum(ch != " " for row in frame for ch in row)
    return enclosed * 20 + filled


def donut_frames() -> list[list[str]]:
    frames = []
    for k in range(FRAMES):
        turn = math.tau * k / FRAMES
        # Second axis at half speed still closes: 2 turns of A, 1 of B, both multiples of τ.
        # B spins twice per revolution of A, and both land on a multiple of τ.
        frames.append(render_donut(turn, turn * 2.0))
    best = max(range(FRAMES), key=lambda i: hole_score(frames[i]))
    return frames[best:] + frames[:best]


def noise_frames() -> list[str]:
    rng = random.Random(303)
    frames = []
    for _ in range(6):
        frames.append("".join(rng.choice(NOISE) for _ in range(len(NAME))))
    return frames


def esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def text_block(rows: list[str], x: float, y: float, size: float, leading: float, fill: str, anchor: str = "middle") -> str:
    lines = []
    for i, row in enumerate(rows):
        dy = "0" if i == 0 else f"{leading}"
        lines.append(
            f'<tspan x="{x}" dy="{dy}">{esc(row.rstrip()) if anchor == "start" else esc(row)}</tspan>'
        )
    # Keep trailing spaces when centered so the torus stays put. xml:space on text.
    return (
        f'<text xml:space="preserve" text-anchor="{anchor}" font-family="JB, ui-monospace, monospace" '
        f'font-size="{size}" fill="{fill}" x="{x}" y="{y}">{"".join(lines)}</text>'
    )


def stylesheet(theme_name: str, n_donut: int, n_noise: int) -> str:
    # Donut overlays: hidden at 0% (freeze shows the base frame underneath).
    rules = [
        "@keyframes blink { 0%, 46% { opacity: 1;} 50%, 100% { opacity: 0;} }",
        ".cursor { animation: blink 1.15s steps(1, end) infinite; }",
    ]
    slot = 100.0 / n_donut
    for i in range(1, n_donut):
        start = i * slot
        end = (i + 1) * slot
        rules.append(
            f".d{i} {{ animation: d{i} {CYCLE}s linear infinite; opacity: 0; }}"
        )
        rules.append(
            "@keyframes d{i} {{"
            "0%, {a:.3f}% {{ opacity: 0; }}"
            "{b:.3f}%, {c:.3f}% {{ opacity: 1; }}"
            "{d:.3f}%, 100% {{ opacity: 0; }}"
            "}}".format(i=i, a=start, b=start + 0.05, c=min(end, 99.9), d=min(end + 0.05, 100))
        )
    # Name noise plays in a short window, then the real name (painted underneath) holds.
    noise_slot = 16.0 / max(n_noise, 1)
    for i in range(n_noise):
        start = 18.0 + i * noise_slot
        end = start + noise_slot
        rules.append(f".n{i} {{ animation: n{i} {CYCLE}s linear infinite; opacity: 0; }}")
        rules.append(
            "@keyframes n{i} {{"
            "0%, {a:.3f}% {{ opacity: 0; }}"
            "{b:.3f}%, {c:.3f}% {{ opacity: 1; }}"
            "{d:.3f}%, 100% {{ opacity: 0; }}"
            "}}".format(i=i, a=start, b=start + 0.08, c=end, d=min(end + 0.08, 100))
        )
    rules.append(
        "@media (prefers-reduced-motion: reduce) {"
        ".cursor, .d, .n { animation: none !important; }"
        ".d, .n { opacity: 0 !important; }"
        "}"
    )
    return "\n".join(rules)


TERMINAL = [
    ("prompt", "ij03l@uprail:~$ whoami"),
    ("out", "ij03l"),
    ("gap", ""),
    ("prompt", "ij03l@uprail:~$ cat uprail.txt"),
    ("out", "STATUS: LIVE"),
    ("out", "identity-based payments for everyone"),
    ("out", "uprail.world   ·   @uprailworld"),
    ("gap", ""),
    ("prompt", "ij03l@uprail:~$ ls ./archive"),
    ("out", "exhibot   craly   jence   fluffypoly   crixen"),
]


def build_svg(theme_name: str, font_b64: str, frames: list[list[str]], noises: list[str]) -> str:
    theme = THEMES[theme_name]
    css = stylesheet(theme_name, len(frames), len(noises))
    donut_x = WIDTH / 2
    donut_y = DONUT_Y
    donut_size = DONUT_SIZE
    donut_lead = DONUT_LEAD
    parts: list[str] = []

    def add(chunk: str) -> None:
        parts.append(chunk)

    add(
        f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc">
<title id="title">IJ03L — founder at Uprail, security researcher, robotics</title>
<desc id="desc">A phosphor terminal. An ASCII torus turns in the center. IJ03L resolves out of noise. A session prints whoami, the live Uprail uplink, and the archived project names.</desc>
<defs>
<style type="text/css"><![CDATA[
@font-face {{
  font-family: 'JB';
  font-style: normal;
  font-weight: 400;
  src: url(data:font/ttf;base64,{font_b64}) format('truetype');
}}
{css}
]]></style>
<filter id="glow" x="-15%" y="-15%" width="130%" height="130%">
  <feGaussianBlur stdDeviation="1.4" result="b"/>
  <feMerge>
    <feMergeNode in="b"/>
    <feMergeNode in="SourceGraphic"/>
  </feMerge>
</filter>
<pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
  <rect width="4" height="1" fill="{theme["scan"]}" opacity="{theme["scan_opacity"]}"/>
</pattern>
<linearGradient id="bezel" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="{theme["bg2"]}"/>
  <stop offset="1" stop-color="{theme["bg"]}"/>
</linearGradient>
</defs>
<rect width="{WIDTH}" height="{HEIGHT}" rx="18" fill="url(#bezel)"/>
<rect x="1.5" y="1.5" width="{WIDTH - 3}" height="{HEIGHT - 3}" rx="16" fill="none" stroke="{theme["line"]}" stroke-opacity="{theme["line_opacity"]}"/>
'''
    )
    # HUD corners and chrome. These do not animate.
    for x, y, dx, dy in (
        (18, 18, 14, 14),
        (WIDTH - 18, 18, -14, 14),
        (18, HEIGHT - 18, 14, -14),
        (WIDTH - 18, HEIGHT - 18, -14, -14),
    ):
        add(
            f'<path d="M{x} {y + dy} V{y} H{x + dx}" fill="none" stroke="{theme["fg"]}" stroke-opacity="0.7" stroke-width="1.4"/>'
        )
    add(
        f'<text x="40" y="42" fill="{theme["dim"]}" font-family="JB, ui-monospace, monospace" font-size="13">SYS // PROFILE</text>'
    )
    add(
        f'<circle class="cursor" cx="{WIDTH - 118}" cy="38" r="4" fill="{theme["fg"]}"/>'
        f'<text x="{WIDTH - 106}" y="42" fill="{theme["fg"]}" font-family="JB, ui-monospace, monospace" font-size="13">ONLINE</text>'
    )

    # Name. Base glyphs stay put; noise frames sit on top and start invisible.
    add(
        f'<text x="{WIDTH / 2}" y="{NAME_Y}" text-anchor="middle" fill="{theme["fg"]}" font-family="JB, ui-monospace, monospace" font-size="54" letter-spacing="10" filter="url(#glow)">{NAME}</text>'
    )
    for i, word in enumerate(noises):
        add(
            f'<text class="n n{i}" x="{WIDTH / 2}" y="{NAME_Y}" text-anchor="middle" fill="{theme["fg"]}" font-family="JB, ui-monospace, monospace" font-size="54" letter-spacing="10">{esc(word)}</text>'
        )
    add(
        f'<text x="{WIDTH / 2}" y="{ROLE_Y}" text-anchor="middle" fill="{theme["dim"]}" font-family="JB, ui-monospace, monospace" font-size="14" letter-spacing="1.5">FOUNDER @ UPRAIL    ·    SECURITY RESEARCHER    ·    ROBOTICS</text>'
    )

    # Torus. Frame 0 is the static picture; later frames cross-fade over it.
    add('<g filter="url(#glow)">')
    add(text_block(frames[0], donut_x, donut_y, donut_size, donut_lead, theme["fg"]))
    for i, frame in enumerate(frames[1:], start=1):
        add(f'<g class="d d{i}" opacity="0">')
        add(text_block(frame, donut_x, donut_y, donut_size, donut_lead, theme["fg"]))
        add("</g>")
    add("</g>")

    # Session.
    panel_top = PANEL_TOP
    add(
        f'<rect x="36" y="{panel_top}" width="{WIDTH - 72}" height="148" rx="10" fill="{theme["panel"]}" stroke="{theme["line"]}" stroke-opacity="0.25"/>'
    )
    y = panel_top + 24
    cursor_at = None
    for kind, value in TERMINAL:
        if kind == "gap":
            y += 8
            continue
        color = theme["fg"] if kind == "prompt" else theme["dim"]
        add(
            f'<text x="52" y="{y}" fill="{color}" font-family="JB, ui-monospace, monospace" font-size="14">{esc(value)}</text>'
        )
        if value.endswith("ls ./archive"):
            cursor_at = (52 + len(value) * 8.4 + 6, y - 12)
        y += 18
    if cursor_at:
        add(
            f'<rect class="cursor" x="{cursor_at[0]:.1f}" y="{cursor_at[1]:.1f}" width="8" height="14" fill="{theme["fg"]}"/>'
        )

    # Fine CRT texture only. A moving bar cut across the torus, so it stays out.
    add(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#scanlines)" pointer-events="none"/>')
    add("</svg>\n")
    return "".join(parts)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    font_b64 = subset_font()
    frames = donut_frames()
    noises = noise_frames()
    # Show one frame in the log so a bad torus is obvious.
    print("base torus:")
    print("\n".join(frames[0]))
    for name in THEMES:
        svg = build_svg(name, font_b64, frames, noises)
        path = ASSETS / f"hero-{name}.svg"
        path.write_text(svg, encoding="utf-8")
        print(f"{path.name}: {path.stat().st_size / 1024:.1f} KiB")


if __name__ == "__main__":
    main()
