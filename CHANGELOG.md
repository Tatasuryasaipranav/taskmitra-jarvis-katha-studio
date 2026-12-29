# Changelog

All notable hackathon milestones for **TaskMitra JARVIS × Katha Studio** (*Sarvam AI Year-End Hackathon, Dec 25 – Dec 30, 2026*).

## v3.0.0 — Day 5 Final Shipped Release (Dec 29, 2026)
- **Production Release `v3.0.0` (`Shipped`)** — Added `localStorage` persistence, `.txt` **Export**, **Clear**, and `Ctrl+Enter` shortcut to **Focus Sprint**, installable PWA manifest (`/manifest.webmanifest`), `/robots.txt`, `theme-color`, **60-Second Judge Quick-Test Guide** in `README.md`, fixed cold-start `library_json: warn` audit race (**7/7 `pass`** even on first Vercel cold hit), and expanded suite to **22 passing tests**.

## Day 3 — Dec 27, 2026
- **Demo Video v2** — Published updated 68s YouTube demo (`https://youtu.be/Dn-97DO-UZo`) covering all 3 tabs (**Focus Sprint**, **Katha Studio**, **JARVIS Core**), live 4-model latency chart & gapless benchmarks; updated `README.md` badge & thumbnail.
- **Focus Sprint (`Resolution 05: Stop Procrastinating`) + Instant Vercel Demo + Benchmarks** — Added `focus_sprint.py` (`sarvam-prism` friction diagnosis, `sarvam-105b` timed sprint planner & `"I Fell Behind · Replan"`, `bulbul:v4-flash` spoken coach, live Pomodoro timer, 1-click Katha Study Recap bridge), pre-seeded featured 48 kHz gapless episode (`assets/featured_episode/`) for instant Vercel cold-start playback, `docs/BENCHMARKS.md` (`sarvam-105b` **`267 ms`** vs `qwen38-27b` `410 ms` vs `deepseekv4.1-flash-1214` `462 ms` vs `gemma4` `969 ms`), UI select alignment polish, and **20 passing tests**.
- **Demo Video** — Published 60s YouTube demo (`https://youtu.be/U0sFvJkstCQ`) featuring real mastered 48 kHz multi-voice episode audio and live app UI, linked at the top of `README.md`.
- **`815b63e`** — Added complete GitHub docs suite (`docs/ARCHITECTURE.md`, `docs/API.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `.env.example`, issue/PR templates) and updated repo description + 9 topics.
- **`a255905`** — Fixed CI audit test (`SARVAM_API_KEY` presence mock on secretless runners); **GitHub Actions CI passing**.
- **`fe021ef`** — Added GitHub Actions CI workflow (`.github/workflows/ci.yml`), MIT `LICENSE`, verified UI screenshots in `docs/screenshots/`, Open Graph / Twitter Card metadata, `/docs` link, and **1-click Instant 2-Min Demo Story** button on empty stage.
- **`ea14521`** — Security & audit hardening:
  - Strict `_safe_episode_dir()` path traversal guard across all episode storage operations.
  - `_safe_error_detail()` stripping raw SDK HTTP headers from error responses + `job_id` validation (`400`/`404`).
  - Upload & base64 size caps (`16M` chars, `15 MB`/file, `25 MB` / `10` files combined).
  - Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) + inline SVG `/favicon.ico` (`200`).
  - Serverless `/tmp` disk headroom threshold (`0.05 GB` on Vercel → **7/7 audit checks `pass`**).
  - Expanded test suite to **15 deterministic unit & regression tests**.
- **`6e30abd`** — Added optional [`samvaad_bridge.py`](samvaad_bridge.py) (`GET /api/katha/voice-agent/samvaad`) & honest [`docs/COWORK_AND_SAMVAAD.md`](docs/COWORK_AND_SAMVAAD.md) setup guide.
- **`c0aa792` / `fb27e16`** — Added **Sarvam Dictate (`dictate-v1`)**, **Content Studio Dubbing (`client.dubbing`)**, **Malayalam (`ml-IN`)** & **Odia (`od-IN` / `or-IN`)** 100%-native casts (**10 Indian languages + English, 13 live Sarvam products**), `Cache-Control: no-store` on `/`, `scripts/render_demo_video.py` (60s H.264/AAC MP4 with real mastered episode audio), and initial 11-test suite.

## Day 2 — Dec 26, 2026
- **`7a4470c`** — Integrated **Sarvam Token Factory** serverless open-weight Story Spark brainstormer (`gemma4`, `qwen38-27b`, `deepseekv4.1-flash-1214`), verified live on Vercel with SSO Protection disabled, and upgraded `README.md` with architecture diagram & gapless benchmarks.

## Day 1 — Dec 25, 2026
- **`b96e9d4`** — Fixed Linux serverless `psutil.sensors_battery()` crash & unkeyed library read guards on Vercel.
- **`83fb37d`** — Added Vercel Fluid Compute configuration (`vercel.json`, `.vercelignore`, `HTTP 206` MP3 chunked streaming).
- **`ce6b6a2`** — Initial public release: **Katha Studio** (natural, sweet, 100%-native 48 kHz multi-voice storytelling, Sweetness Gate, cinema-gapless `audio_master.py`, Sarvam Vision multi-photo/PDF OCR, Pause & Ask Companion, Pronunciation Dictionary, Instant Voice Cloning) + **JARVIS Core** (16 allowlisted OS tools, Prism Safety Gate, Undo Ledger) + 24-hour internal audit.
