# Architecture — TaskMitra JARVIS × Katha Studio

TaskMitra Studio unifies two sovereign Indic AI workflows inside a single **FastAPI** application powered exclusively by **`SARVAM_API_KEY`**.

---

## 1. High-Level Flow

```mermaid
flowchart TB
    Client["Web Studio UI (HTML / CSS / Vanilla JS)"] --> API["FastAPI Server (app.py)"]
    API --> MW["Security Headers Middleware\n(nosniff, DENY, Referrer, Mic-only)"]
    MW --> Katha["Katha Studio Engine (katha_service.py)"]
    MW --> Jarvis["JARVIS Core Agent (jarvis_agent.py)"]
    MW --> Audit["24h Internal Health Audit (internal_audit.py)"]

    Katha --> Dictate["dictate-v1\n(filler-free script polish)"]
    Katha --> TF["Token Factory\n(gemma4 / qwen38-27b / deepseekv4.1-flash-1214)"]
    Katha --> Vision["sarvam-vision\n(multi-photo & PDF OCR)"]
    Katha --> Mayura["mayura:v1\n(colloquial adaptation)"]
    Katha --> Director["sarvam-105b\n(multi-act director & 3-voice cast)"]
    Director --> Critic["sarvam-prism\n(Sweetness & Baby-Safety Critic Gate)"]
    Critic --> TTS["bulbul:v4-flash / bulbul:v4-pro\n(48 kHz + Pronunciation Dict + Voice Clone)"]
    TTS --> Master["audio_master.py\n(RMS trim + 30ms crossfade + CBR 128k MP3)"]
    Master --> Stream["HTTP 206 Byte-Range Continuous Stream"]
    Master --> Dub["Content Studio Dubbing (client.dubbing)"]

    Jarvis --> STT["saaras:v4 (code-mixed STT)"]
    STT --> Planner["sarvam-105b (JSON tool planner)"]
    Planner --> Safety["sarvam-prism (OS Risk Gate)"]
    Safety -->|safe| Tools["16 Allowlisted OS Tools + Undo Ledger (jarvis_tools.py)"]
    Safety -->|dangerous| Approval["Human Approve / Cancel Queue"]
    Planner -->|create_audio_drama| Katha
```

---

## 2. Cinema-Gapless Audio Mastering (`audio_master.py`)

Raw TTS clips include **115–262 ms** of leading/trailing silence, and swapping `<audio src>` between lines introduces extra browser decoding delay. Our mastering pipeline fixes both:

1. **Decode:** Every generated line MP3 is decoded to 48 kHz mono `float32` PCM via bundled `imageio-ffmpeg`.
2. **Adaptive RMS Trim:** `_find_speech_bounds()` uses a dual threshold (`SILENCE_FLOOR_ABS = 0.0045`, `SILENCE_FLOOR_REL = 0.018` of clip peak) and preserves a gentle **`25 ms` breath cushion** on both sides.
3. **Soft Leveling & Edge Fades:** `_normalize_gentle()` targets `RMS = 0.115` (~`-18.8 dBFS`) with a `-1.0 dBFS` safety ceiling (`MAX_PEAK = 0.89`), followed by **`10 ms` raised-cosine fades** to eliminate clicks.
4. **Equal-Power Crossfade:** Consecutive speaker turns overlap by **`30 ms`** using sin/cos crossfade curves, bringing perceived turn gaps from `115–262 ms` down to **`~0 ms`**.
5. **Single Continuous Stream:** Encodes one **48 kHz CBR `128 kbps` MP3** with Xing header and records sample-accurate `start_sec` / `end_sec` timestamps per line so the browser plays **one unmuted `<audio controls>` element** while highlighting characters and subtitles in real time.

---

## 3. Serverless Vercel vs Local Windows Runtime

| Capability | Local Windows (`127.0.0.1:8000`) | Vercel Production (Fluid Compute) |
| --- | --- | --- |
| Python Runtime | Python 3.11+ | Python 3.12 (`maxDuration: 300s`) |
| Storage Root | `./data/` (persistent) | `/tmp/taskmitra_data/` (ephemeral) |
| Episode Rendering | Act 1 immediate + background thread | Synchronous `wait_for_all=True` |
| Audio Streaming | Direct or `HTTP 206` chunks | `HTTP 206` streaming (bypasses 4.5 MB cap) |
| Internal Audit | Startup + 24 h daemon scheduler | On-demand + `serverless_init` (`0.05 GB` `/tmp` floor) |
| OS Tools (JARVIS) | Full Windows control + Undo Ledger | Cloud-safe sandbox & guarded stubs |

---

## 4. Security & Reliability Design

- **Single Provider Key:** Reads `SARVAM_API_KEY` from environment only; zero external AI keys (Gemini/OpenAI/Anthropic).
- **Allowlisted OS Execution:** `jarvis_tools.py` exposes 16 structured tools with **no shell/cmd/PowerShell exec tool**; every tool call is risk-scored by `sarvam-prism` before execution.
- **Path Traversal Defense:** `library_store._safe_episode_dir()` enforces `^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$` and `.resolve().relative_to(EPISODES_DIR.resolve())`.
- **Resource & Abuse Limits:** `16M` char cap on base64 audio payloads; `15 MB` per uploaded file; `25 MB` / `10` files combined for Vision OCR.
- **Safe Error Hygiene:** `app._safe_error_detail()` prevents upstream SDK HTTP header dumps or tracebacks from leaking into JSON responses.
- **HTTP Hardening:** `Cache-Control: no-store` on `/`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy: microphone=(self)`.

---

## 5. Module Map

| File | Responsibility |
| --- | --- |
| `app.py` | FastAPI routes, Pydantic validation, middleware, `HTTP 206` streaming, SVG favicon |
| `katha_service.py` | 13-product storytelling engine, Token Factory, Dictate, Vision OCR, Sweetness Gate, Content Studio Dubbing |
| `audio_master.py` | `ffmpeg` + `numpy` gapless dialogue trimming, soft leveling, crossfade & timing |
| `library_store.py` | Thread-safe JSON store, 10 Indian languages (+ EN) native voice rosters, path-safe episode storage |
| `jarvis_agent.py` | `saaras:v4` → `sarvam-105b` → `sarvam-prism` → `105b-conversations` → `bulbul` OS agent |
| `jarvis_tools.py` | 16 allowlisted desktop/sandbox tools, human approval queue & Undo Ledger |
| `samvaad_bridge.py` | Optional `sarvam-conv-ai-sdk` hosted Voice Agents bridge |
| `internal_audit.py` | 7-check automated 24-hour integrity monitor |
| `static/` | Responsive glassmorphic Theater & JARVIS HUD (`index.html`, `styles.css`, `app.js`) |
| `tests/test_studio_integrity.py` | 15 deterministic unit & security regression tests |
