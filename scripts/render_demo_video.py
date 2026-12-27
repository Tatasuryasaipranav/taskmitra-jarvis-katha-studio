"""Render the updated 68-second 1280x720 H.264/AAC demo video (v2 — Resolution 05: Stop Procrastinating).

Showcases all 3 verified tabs (Focus Sprint, Katha Studio, JARVIS Core),
13 live Sarvam AI products, 10 Indian languages (+EN), real 4-model latency benchmarks,
cinema-gapless audio mastering, green GitHub Actions CI & 20/20 passing tests,
over real mastered 48 kHz multi-voice audio.

Run:
    .\\venv\\Scripts\\python.exe scripts\\render_demo_video.py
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


def _base_canvas(tag: str, title: str, subtitle: str, tag_color=MINT) -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([32, 28, W - 32, H - 28], radius=24, fill=CARD, outline=BORDER, width=2)
    f_tag = _font(17, bold=True)
    tw = int(draw.textlength(tag, font=f_tag))
    draw.rounded_rectangle([68, 56, 68 + tw + 34, 90], radius=17, fill=(24, 34, 48), outline=tag_color, width=2)
    draw.text((85, 64), tag, font=f_tag, fill=tag_color)
    draw.text((68, 108), title, font=_font(41, bold=True), fill=TEXT)
    draw.text((68, 162), subtitle, font=_font(21), fill=MUTED)
    draw.text((68, H - 60), "TaskMitra JARVIS x Katha Studio  |  Resolution 05: Stop Procrastinating", font=_font(16), fill=MUTED)
    draw.text((W - 435, H - 60), "taskmitra-jarvis-katha-studio.vercel.app", font=_font(16, bold=True), fill=CYAN)
    return img, draw


def _save_title_slide(path: Path) -> None:
    img, draw = _base_canvas(
        "SARVAM AI YEAR-END HACKATHON  |  RESOLUTION 05: STOP PROCRASTINATING",
        "TaskMitra JARVIS x Katha Studio",
        "Focus Sprint coach + cinema-gapless 48 kHz storytelling + Prism-guarded voice agent",
        tag_color=MINT,
    )
    stats = [
        ("13", "Live Sarvam Products", AMBER),
        ("10 + 1", "Indian Langs + EN", CYAN),
        ("~0 ms", "Turn Gap (Crossfade)", MINT),
        ("20 / 20", "Tests + Green CI", PINK),
    ]
    cw = 260
    x0 = 68
    for i, (num, lbl, col) in enumerate(stats):
        x = x0 + i * (cw + 32)
        draw.rounded_rectangle([x, 260, x + cw, 420], radius=18, fill=(13, 19, 31), outline=col, width=2)
        draw.text((x + 26, 294), num, font=_font(46, bold=True), fill=col)
        draw.text((x + 26, 364), lbl, font=_font(19), fill=TEXT)

    draw.rounded_rectangle([68, 466, W - 68, 610], radius=18, fill=(13, 19, 31), outline=BORDER, width=1)
    draw.text((98, 492), "Now Playing Behind This Demo (100% Real Sarvam Audio):", font=_font(20, bold=True), fill=AMBER)
    draw.text((98, 530), "\"The Two Cute Little Cats\" — 3 distinct native Hindi voices (Grandmother, Boy, Friend)", font=_font(20), fill=TEXT)
    draw.text((98, 566), "48 kHz Bulbul v4-flash + Sweetness Gate (92% Baby-Safe) + 30 ms equal-power crossfade", font=_font(18), fill=MUTED)
    img.save(path, "PNG")


def _save_ui_slide(path: Path, shot_path: Optional[Path], tag: str, heading: str, caption: str, tag_color=CYAN) -> None:
    img, draw = _base_canvas(tag, heading, caption, tag_color=tag_color)
    box = (68, 206, W - 68, H - 78)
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
        "13 LIVE SARVAM AI PRODUCTS  |  ONE KEY",
        "Full-Stack Sovereign Indic Pipeline",
        "Zero external AI keys — every workflow runs exclusively on SARVAM_API_KEY",
        tag_color=AMBER,
    )
    items = [
        ("bulbul:v4-flash", "48 kHz sweet storytelling + coach", AMBER),
        ("bulbul:v4-pro", "Expressive multi-voice drama (EA)", AMBER),
        ("sarvam-prism", "Sweetness, Safety & Friction Gate", PINK),
        ("sarvam-105b", "267 ms sprint & story director", CYAN),
        ("105b-conversations", "In-character Pause & Ask agent", CYAN),
        ("saaras:v4", "Code-mixed voice commands & Q&A", MINT),
        ("sarvam-vision", "Multi-photo / PDF OCR + screen", MINT),
        ("mayura:v1", "Colloquial Indic translation", AMBER),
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
        y = 214 + r * (ch + 16)
        draw.rounded_rectangle([x, y, x + cw, y + ch], radius=12, fill=(13, 19, 31), outline=col, width=2)
        draw.text((x + 16, y + 11), name, font=_font(20, bold=True), fill=col)
        draw.text((x + 16, y + 40), desc, font=_font(16), fill=TEXT)
    img.save(path, "PNG")


def _save_benchmark_slide(path: Path) -> None:
    img, draw = _base_canvas(
        "VERIFIED LIVE BENCHMARKS  |  DEC 27, 2026",
        "Fastest Structured Planner & Zero-Gap Audio",
        "Measured live on Sarvam API (reasoning_effort='none') and mastered 48 kHz MP3s",
        tag_color=CYAN,
    )
    # Left panel: 4-model latency bar chart
    draw.rounded_rectangle([68, 218, 628, 560], radius=16, fill=(13, 19, 31), outline=CYAN, width=2)
    draw.text((92, 238), "Task Breakdown Latency (ms, lower is better)", font=_font(19, bold=True), fill=CYAN)
    bars = [
        ("sarvam-105b", 267, "267 ms (88 tok)", MINT),
        ("qwen38-27b", 410, "410 ms (138 tok)", CYAN),
        ("deepseekv4.1-flash", 462, "462 ms (103 tok)", AMBER),
        ("gemma4", 969, "969 ms (87 tok)", PINK),
    ]
    by = 292
    for label, ms, val_txt, col in bars:
        draw.text((92, by), label, font=_font(17, bold=True), fill=TEXT)
        bw = max(24, int(330 * ms / 1000))
        draw.rounded_rectangle([92, by + 26, 92 + bw, by + 48], radius=8, fill=col)
        draw.text((92 + bw + 10, by + 26), val_txt, font=_font(16), fill=col)
        by += 64

    # Right panel: Gapless audio benchmark
    draw.rounded_rectangle([652, 218, W - 68, 560], radius=16, fill=(13, 19, 31), outline=MINT, width=2)
    draw.text((676, 238), "Cinema-Gapless Turn Gaps (Before to After)", font=_font(19, bold=True), fill=MINT)
    rows = [
        ("1% Rule (43 scenes)", "6.69s cut", "126.7ms to ~0ms"),
        ("Story 44 scenes", "6.28s cut", "114.6ms to ~0ms"),
        ("Two Little Cats (8)", "1.61s cut", "176.1ms to ~0ms"),
        ("Tomato / Chili (8)", "1.33s cut", "142.7ms to ~0ms"),
        ("Sunshine Curry (8)", "1.18s cut", "120.3ms to ~0ms"),
    ]
    ry = 292
    for ep, cut, gap in rows:
        draw.rounded_rectangle([676, ry, W - 92, ry + 42], radius=8, fill=(20, 29, 44), outline=BORDER, width=1)
        draw.text((690, ry + 11), ep, font=_font(16), fill=TEXT)
        draw.text((882, ry + 11), cut, font=_font(16), fill=CYAN)
        draw.text((985, ry + 11), gap, font=_font(16, bold=True), fill=MINT)
        ry += 51

    # Bottom banner: 10 Indian languages + EN
    draw.rounded_rectangle([68, 580, W - 68, 634], radius=12, fill=(13, 19, 31), outline=AMBER, width=1)
    draw.text((92, 595), "10 Indian Languages + EN (100% Native Voices):  Telugu · Hindi · Tamil · Kannada · Malayalam · Odia · Marathi · Bengali · Gujarati · Punjabi · English (IN)", font=_font(16), fill=TEXT)
    img.save(path, "PNG")


def _save_cta_slide(path: Path) -> None:
    img, draw = _base_canvas(
        "READY FOR JUDGES  |  OPEN SOURCE (MIT)",
        "Try TaskMitra Studio Live Right Now",
        "Pre-seeded 48 kHz episode plays instantly on Vercel — zero setup required",
        tag_color=MINT,
    )
    cards = [
        ("LIVE DEMO (INSTANT AUDIO + FOCUS SPRINT)", "https://taskmitra-jarvis-katha-studio.vercel.app", CYAN),
        ("GITHUB REPO (DOCS, BENCHMARKS & GREEN CI)", "https://github.com/Tatasuryasaipranav/taskmitra-jarvis-katha-studio", AMBER),
        ("PRODUCTION QUALITY", "13 Sarvam Products  |  20/20 Passing Tests  |  7/7 Live Vercel Audit Checks Pass  |  MIT License", MINT),
    ]
    y = 248
    for lbl, val, col in cards:
        draw.rounded_rectangle([68, y, W - 68, y + 106], radius=16, fill=(13, 19, 31), outline=col, width=2)
        draw.text((98, y + 19), lbl, font=_font(17, bold=True), fill=col)
        draw.text((98, y + 52), val, font=_font(21), fill=TEXT)
        y += 126
    img.save(path, "PNG")


def render_demo(
    out_path: Path,
    audio_path: Path,
    shot_focus: Optional[Path],
    shot_katha: Optional[Path],
    shot_jarvis: Optional[Path],
    duration_sec: int = 68,
) -> Path:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        slides: List[Tuple[Path, int]] = [
            (tmp / "01_title.png", 8),
            (tmp / "02_focus.png", 13),
            (tmp / "03_katha.png", 12),
            (tmp / "04_jarvis.png", 9),
            (tmp / "05_stack.png", 10),
            (tmp / "06_bench.png", 9),
            (tmp / "07_cta.png", max(6, duration_sec - 61)),
        ]
        _save_title_slide(slides[0][0])
        _save_ui_slide(
            slides[1][0], shot_focus,
            "TAB 1  |  FOCUS SPRINT (RESOLUTION 05: STOP PROCRASTINATING)",
            "Break Paralysis Into 2-Minute Starts & Exact Timed Sprints",
            "Sarvam Prism diagnoses overwhelm (74% risk) + 105B fits 120m exact + 48 kHz voice coach",
            tag_color=MINT,
        )
        _save_ui_slide(
            slides[2][0], shot_katha,
            "TAB 2  |  KATHA STUDIO THEATER (PRE-SEEDED ON VERCEL)",
            "Sweet, Native 48 kHz Multi-Voice Indic Audio Dramas",
            "Dictate + Token Factory + Sweetness Gate + Content Studio Dubbing + zero-gap stream",
            tag_color=AMBER,
        )
        _save_ui_slide(
            slides[3][0], shot_jarvis,
            "TAB 3  |  JARVIS CORE (SAFE DESKTOP VOICE AGENT)",
            "Allowlisted Windows Automation + Prism Safety Gate",
            "16 structured tools (zero shell exec), human Approve/Cancel, Undo Ledger & screen OCR",
            tag_color=CYAN,
        )
        _save_stack_slide(slides[4][0])
        _save_benchmark_slide(slides[5][0])
        _save_cta_slide(slides[6][0])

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
    parser.add_argument("--focus", type=Path, default=Path("docs/screenshots/focus_sprint.png"))
    parser.add_argument("--katha", type=Path, default=Path("docs/screenshots/katha_studio.png"))
    parser.add_argument("--jarvis", type=Path, default=Path("docs/screenshots/jarvis_core.png"))
    parser.add_argument("--audio", type=Path, default=Path("assets/featured_episode/full_episode.mp3"))
    parser.add_argument("--out", type=Path, default=Path("demo/taskmitra_v2_demo.mp4"))
    parser.add_argument("--duration", type=int, default=68)
    args = parser.parse_args()
    out = render_demo(args.out, args.audio, args.focus, args.katha, args.jarvis, args.duration)
    print(f"RENDERED: {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
