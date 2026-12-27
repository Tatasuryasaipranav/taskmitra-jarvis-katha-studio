"""Render a real 60-second 1280x720 H.264/AAC demo video for YouTube & Sarvam Hackathon judging.

Uses:
- Real mastered 48 kHz multi-voice audio from an actual Katha Studio episode (no fake audio)
- Optional live app screenshot(s) composited into sleek dark studio presentation slides
- Bundled imageio-ffmpeg binary (zero external installs required)

Run:
    .\\venv\\Scripts\\python.exe scripts\\render_demo_video.py --screenshot path\\to\\ui.png
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
BG = (11, 15, 23)
CARD = (20, 27, 41)
BORDER = (52, 68, 96)
AMBER = (232, 168, 73)
CYAN = (34, 211, 238)
MINT = (110, 231, 183)
PINK = (240, 140, 174)
TEXT = (244, 246, 250)
MUTED = (158, 170, 192)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _base_canvas(tag: str, title: str, subtitle: str) -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    # Subtle studio glow accents
    draw.rounded_rectangle([32, 28, W - 32, H - 28], radius=24, fill=CARD, outline=BORDER, width=2)
    draw.rounded_rectangle([68, 56, 68 + max(240, len(tag) * 11), 90], radius=17, fill=(38, 44, 58), outline=AMBER, width=1)
    draw.text((84, 63), tag, font=_font(18, bold=True), fill=AMBER)
    draw.text((68, 108), title, font=_font(42, bold=True), fill=TEXT)
    draw.text((68, 164), subtitle, font=_font(22), fill=MUTED)
    # Footer watermark
    draw.text((68, H - 62), "TaskMitra JARVIS x Katha Studio  |  Sarvam AI Year-End Hackathon", font=_font(16), fill=MUTED)
    draw.text((W - 430, H - 62), "taskmitra-jarvis-katha-studio.vercel.app", font=_font(16, bold=True), fill=CYAN)
    return img, draw


def _save_title_slide(path: Path) -> None:
    img, draw = _base_canvas(
        "SARVAM AI YEAR-END HACKATHON  ·  DAY 3",
        "TaskMitra JARVIS × Katha Studio",
        "Cinema-gapless 48 kHz Indic storytelling + Prism-guarded voice desktop agent",
    )
    stats = [
        ("13", "Live Sarvam Products", AMBER),
        ("10 + 1", "Indian Languages + EN", CYAN),
        ("~0 ms", "Crossfaded Turn Gap", MINT),
        ("11 / 11", "Passing Integrity Tests", PINK),
    ]
    cw = 260
    x0 = 68
    for i, (num, lbl, col) in enumerate(stats):
        x = x0 + i * (cw + 32)
        draw.rounded_rectangle([x, 265, x + cw, 425], radius=18, fill=(13, 19, 31), outline=col, width=2)
        draw.text((x + 28, 300), num, font=_font(48, bold=True), fill=col)
        draw.text((x + 28, 368), lbl, font=_font(19), fill=TEXT)

    draw.rounded_rectangle([68, 470, W - 68, 610], radius=18, fill=(13, 19, 31), outline=BORDER, width=1)
    draw.text((98, 495), "Real Multi-Voice Audio Playing Behind This Demo:", font=_font(20, bold=True), fill=AMBER)
    draw.text((98, 534), "Episode: \"The Two Cute Little Cats\" — 3 distinct native Hindi voices (Grandmother, Boy, Friend)", font=_font(20), fill=TEXT)
    draw.text((98, 568), "Mastered with 48 kHz Bulbul v4-flash + 30 ms equal-power crossfade + Sweetness Gate", font=_font(18), fill=MUTED)
    img.save(path, "PNG")


def _save_ui_slide(path: Path, shot_path: Optional[Path], heading: str, caption: str) -> None:
    img, draw = _base_canvas("LIVE APP DEMO  ·  VERCEL + LOCAL", heading, caption)
    box = (68, 210, W - 68, H - 82)
    draw.rounded_rectangle(box, radius=16, fill=(8, 11, 18), outline=BORDER, width=2)
    if shot_path and shot_path.exists():
        shot = Image.open(shot_path).convert("RGB")
        bw = (box[2] - box[0]) - 16
        bh = (box[3] - box[1]) - 16
        shot.thumbnail((bw, bh), Image.Resampling.LANCZOS)
        ox = box[0] + (box[2] - box[0] - shot.width) // 2
        oy = box[1] + (box[3] - box[1] - shot.height) // 2
        img.paste(shot, (ox, oy))
    else:
        draw.text((120, 400), "Live at https://taskmitra-jarvis-katha-studio.vercel.app", font=_font(30, bold=True), fill=CYAN)
    img.save(path, "PNG")


def _save_stack_slide(path: Path) -> None:
    img, draw = _base_canvas(
        "13 LIVE SARVAM AI PRODUCTS  ·  ONE KEY",
        "Full-Stack Sovereign Indic Pipeline",
        "Every feature runs exclusively on SARVAM_API_KEY — zero external AI keys",
    )
    items = [
        ("bulbul:v4-flash", "48 kHz sweet storytelling + stream", AMBER),
        ("bulbul:v4-pro", "Expressive multi-voice drama (EA)", AMBER),
        ("sarvam-prism", "Sweetness Gate + OS Safety Gate", PINK),
        ("sarvam-105b", "Multi-act director + OS planner", CYAN),
        ("105b-conversations", "In-character Pause & Ask agent", CYAN),
        ("saaras:v4", "Code-mixed voice commands & Q&A", MINT),
        ("sarvam-vision", "Multi-photo / PDF OCR + screen", MINT),
        ("mayura:v1", "Modern colloquial translation", AMBER),
        ("token-factory", "Gemma 4 / Qwen 3.8 / DeepSeek", CYAN),
        ("dictate-v1", "Filler-free story voice dictation", PINK),
        ("content-studio", "Cross-language dubbing + SRT", MINT),
        ("pronunciation-dict", "Custom Indic character names", AMBER),
        ("voice-cloning (beta)", "Consented Mom / Grandma voices", PINK),
    ]
    cols = 3
    cw = 362
    ch = 74
    for i, (name, desc, col) in enumerate(items):
        r, c = divmod(i, cols)
        x = 68 + c * (cw + 28)
        y = 216 + r * (ch + 16)
        draw.rounded_rectangle([x, y, x + cw, y + ch], radius=12, fill=(13, 19, 31), outline=col, width=2)
        draw.text((x + 16, y + 11), name, font=_font(20, bold=True), fill=col)
        draw.text((x + 16, y + 40), desc, font=_font(16), fill=TEXT)
    img.save(path, "PNG")


def _save_benchmark_slide(path: Path) -> None:
    img, draw = _base_canvas(
        "AUDIO ENGINEERING & LANGUAGES",
        "Cinema-Gapless Benchmarks & 10 Indic Languages",
        "Adaptive RMS silence trim + 30 ms equal-power crossfade + single HTTP 206 stream",
    )
    rows = [
        ("1% Rule (43 scenes)", "352.9s → 346.3s", "6.69s trimmed", "126.7ms → ~0ms"),
        ("Story 44 scenes", "345.0s → 338.7s", "6.28s trimmed", "114.6ms → ~0ms"),
        ("Two Little Cats (8)", "71.5s → 69.9s", "1.61s trimmed", "176.1ms → ~0ms"),
        ("Tomato/Chili Trio (8)", "86.4s → 85.1s", "1.33s trimmed", "142.7ms → ~0ms"),
    ]
    y = 225
    draw.text((88, y), "Episode", font=_font(19, bold=True), fill=AMBER)
    draw.text((430, y), "Raw → Mastered", font=_font(19, bold=True), fill=AMBER)
    draw.text((700, y), "Dead Air Cut", font=_font(19, bold=True), fill=AMBER)
    draw.text((930, y), "Turn Gap", font=_font(19, bold=True), fill=AMBER)
    y += 38
    for ep, dur, cut, gap in rows:
        draw.rounded_rectangle([68, y, W - 68, y + 48], radius=10, fill=(13, 19, 31), outline=BORDER, width=1)
        draw.text((88, y + 12), ep, font=_font(19), fill=TEXT)
        draw.text((430, y + 12), dur, font=_font(19), fill=MUTED)
        draw.text((700, y + 12), cut, font=_font(19), fill=CYAN)
        draw.text((930, y + 12), gap, font=_font(19, bold=True), fill=MINT)
        y += 58

    draw.rounded_rectangle([68, 505, W - 68, 616], radius=14, fill=(13, 19, 31), outline=CYAN, width=2)
    draw.text((94, 524), "10 Indian Languages + English (100% Native Voices — Zero Cross-Lingual Drift)", font=_font(20, bold=True), fill=CYAN)
    draw.text((94, 562), "Telugu  ·  Hindi  ·  Tamil  ·  Kannada  ·  Malayalam  ·  Odia  ·  Marathi  ·  Bengali  ·  Gujarati  ·  Punjabi  ·  English (IN)", font=_font(18), fill=TEXT)
    img.save(path, "PNG")


def _save_cta_slide(path: Path) -> None:
    img, draw = _base_canvas(
        "TRY IT LIVE  ·  OPEN SOURCE",
        "Explore TaskMitra Studio Today",
        "Public Vercel deployment, clean GitHub repo, 11 passing integrity tests & 24h audit",
    )
    cards = [
        ("LIVE DEMO", "https://taskmitra-jarvis-katha-studio.vercel.app", CYAN),
        ("GITHUB REPO", "https://github.com/Tatasuryasaipranav/taskmitra-jarvis-katha-studio", AMBER),
        ("VERIFIED QUALITY", "13 Sarvam AI Products  ·  10 Indic Languages + EN  ·  Dictate + Content Studio Dubbing  ·  Gapless 48 kHz", MINT),
    ]
    y = 248
    for lbl, val, col in cards:
        draw.rounded_rectangle([68, y, W - 68, y + 104], radius=16, fill=(13, 19, 31), outline=col, width=2)
        draw.text((98, y + 18), lbl, font=_font(18, bold=True), fill=col)
        draw.text((98, y + 50), val, font=_font(21), fill=TEXT)
        y += 126
    img.save(path, "PNG")


def render_demo(
    out_path: Path,
    audio_path: Path,
    screenshot_primary: Optional[Path] = None,
    screenshot_secondary: Optional[Path] = None,
    duration_sec: int = 60,
) -> Path:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        slides: List[Tuple[Path, int]] = [
            (tmp / "01_title.png", 9),
            (tmp / "02_ui.png", 14),
            (tmp / "03_stack.png", 13),
            (tmp / "04_ui2.png", 9),
            (tmp / "05_bench.png", 9),
            (tmp / "06_cta.png", max(6, duration_sec - 54)),
        ]
        _save_title_slide(slides[0][0])
        _save_ui_slide(slides[1][0], screenshot_primary, "Katha Studio Theater — Live Playback", "Single continuous stream, real-time subtitles, Sweetness Gate & Content Studio Dubbing")
        _save_stack_slide(slides[2][0])
        _save_ui_slide(slides[3][0], screenshot_secondary or screenshot_primary, "Dictate + Token Factory + 10 Indic Languages", "Filler-free voice dictation, Gemma 4 / Qwen 3.8 / DeepSeek sparks & Malayalam + Odia casts")
        _save_benchmark_slide(slides[4][0])
        _save_cta_slide(slides[5][0])

        concat_txt = tmp / "slides.txt"
        lines = []
        for sp, dur in slides:
            safe = str(sp.resolve()).replace("\\", "/")
            lines.append(f"file '{safe}'")
            lines.append(f"duration {dur}")
        lines.append(f"file '{str(slides[-1][0].resolve()).replace(chr(92), '/')}'")
        concat_txt.write_text("\n".join(lines), encoding="utf-8")

        cmd = [
            ffmpeg, "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(audio_path),
            "-t", str(duration_sec),
            "-vf", "fps=24,format=yuv420p",
            "-c:v", "libx264", "-preset", "medium", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-movflags", "+faststart",
            str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {proc.stderr[-600:]}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot", type=Path, default=None)
    parser.add_argument("--screenshot2", type=Path, default=None)
    parser.add_argument("--audio", type=Path, default=Path("data/episodes/the-two-cute-little-cats-ce0cde/full_episode.mp3"))
    parser.add_argument("--out", type=Path, default=Path("demo/taskmitra_day3_demo.mp4"))
    parser.add_argument("--duration", type=int, default=60)
    args = parser.parse_args()
    out = render_demo(args.out, args.audio, args.screenshot, args.screenshot2, args.duration)
    print(f"RENDERED: {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
