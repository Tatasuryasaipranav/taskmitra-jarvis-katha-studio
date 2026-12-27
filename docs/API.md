# REST API Reference

Base URLs:
- **Production (Vercel):** `https://taskmitra-jarvis-katha-studio.vercel.app`
- **Local:** `http://127.0.0.1:8000`
- **Interactive OpenAPI / Swagger UI:** `/docs` · **ReDoc:** `/redoc` · **Schema:** `/openapi.json`

All errors return clean JSON `{ "detail": "..." }` without leaking raw upstream headers.

---

## Core & Health

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Web Studio UI (`Cache-Control: no-store`) |
| `GET` | `/favicon.ico` | Inline SVG brand icon (`image/svg+xml`) |
| `GET` | `/api/health` | Status, `api_key_configured`, 13 Sarvam models & 11 language definitions |
| `GET` | `/api/audit/status` | Latest 7-check audit report, scheduler state & history |
| `POST` | `/api/audit/run` | Trigger a fresh internal integrity audit immediately |

---

## Katha Studio — Creation & Language Tools

| Method | Path | Body / Params | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/katha/library` | — | Starter books, saved episodes, languages, stats, dicts, cloned voices & Token Factory models |
| `POST` | `/api/katha/brainstorm` | `{ theme, language_code, model }` | **Token Factory** (`gemma4`, `qwen38-27b`, `deepseekv4.1-flash-1214`) → 3 sweet story seeds |
| `POST` | `/api/katha/dictate` | `{ audio_base64, audio_mime, audio_filename, language_code }` | **Sarvam Dictate (`dictate-v1`)** → raw transcript + filler-free polished text |
| `POST` | `/api/katha/vision/extract` | `multipart/form-data`: `files[]` (≤10, ≤15 MB ea, ≤25 MB total), `language_code` | **Sarvam Vision** multi-photo / PDF OCR |
| `POST` | `/api/katha/episodes/generate` | `{ title, source_text, language_code, mode, length_preset, fidelity, tts_model, ... }` | Directs & synthesizes a gapless 48 kHz multi-voice episode through the Sweetness Gate |

---

## Katha Studio — Playback, Q&A, Dubbing & Quiz

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/katha/episodes/{episode_id}` | Episode metadata, cast, timings & lines *(alias: `/api/episodes/{episode_id}`)* |
| `GET` | `/api/katha/episodes/{episode_id}/audio` | Continuous MP3 stream with **`HTTP 206`** byte-range seeking *(alias: `/api/episodes/{episode_id}/audio`)* |
| `GET` | `/api/katha/episodes/{episode_id}/lines/{line_index}/audio` | Individual scene MP3 *(alias: `/api/episodes/{episode_id}/lines/{line_index}/audio`)* |
| `GET` | `/api/katha/episodes/{episode_id}/script` | Download plain-text multi-voice script |
| `POST` | `/api/katha/episodes/{episode_id}/speak-stream` | Low-latency 24 kHz streaming speech preview |
| `POST` | `/api/katha/episodes/{episode_id}/interrupt` | **Pause & Ask** Voice Companion (`saaras:v4 → 105b-conversations → bulbul:v4-flash`) |
| `POST` | `/api/katha/episodes/{episode_id}/quiz` | Score the 2-question retention quiz & update XP/streak |
| `POST` | `/api/katha/episodes/{episode_id}/dub` | Send episode MP3 to **Sarvam Content Studio Dubbing** (`audio` + `.srt`; maps `od-IN → or-IN`) |
| `GET` | `/api/katha/dub/{job_id}` | Poll Content Studio dubbing job status (`400` invalid ID, `404` missing job) |
| `DELETE` | `/api/katha/episodes/{episode_id}` | Path-safe delete of an episode and its MP3 files |

---

## Voices, Pronunciation & Samvaad Bridge

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/katha/voice-agent/status` | Active built-in Voice Agent pipeline + optional Samvaad status |
| `GET` | `/api/katha/voice-agent/samvaad` | Optional `sarvam-conv-ai-sdk` bridge status & `InteractionConfig` blueprint |
| `POST` | `/api/katha/pronunciation` | Create custom pronunciation dictionary on Sarvam |
| `DELETE` | `/api/katha/pronunciation/{dict_id}` | Delete pronunciation dictionary |
| `GET` | `/api/katha/voices` | List consented Instant Voice Cloning voices |
| `POST` | `/api/katha/voices/clone` | Upload 10–15s voice sample (≤15 MB, requires `consent=true`) |
| `DELETE` | `/api/katha/voices/{voice_id}` | Delete cloned voice |

---

## Focus Sprint (`Resolution 05: Stop Procrastinating`)

| Method | Path | Body | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/focus/plan` | `{ goal, hours_available, language_code, model }` | Prism friction diagnosis + 2-minute starter + timed sprint plan + 48 kHz spoken coach |
| `POST` | `/api/focus/replan` | `{ goal, remaining_sprints, minutes_left, language_code, reason }` | Zero-guilt dynamic re-planning when behind schedule + spoken encouragement |

---

## JARVIS Core (Desktop OS Agent)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/telemetry` | CPU, RAM, disk & battery telemetry (Linux serverless safe) |
| `GET` | `/api/state` | Sandbox files, pending Prism approvals, Undo stack & audit log |
| `POST` | `/api/settings/dry-run` | Toggle `LIVE OS` vs `DRY RUN` mode |
| `POST` | `/api/sandbox/seed` | Seed sample messy files for safe demoing |
| `POST` | `/api/agent/command` | Execute voice/text command through `saaras:v4 → 105b → prism → tools` |
| `POST` | `/api/agent/approve/{approval_id}` | Approve or cancel a Prism-paused dangerous action |
| `POST` | `/api/agent/undo` | Reverse the latest reversible OS action |
| `GET` | `/api/screen/latest` | Serve latest captured desktop screenshot (`image/png`) |

---

## Example Requests

```bash
# Health check
curl https://taskmitra-jarvis-katha-studio.vercel.app/api/health

# Token Factory open-weight brainstorm (Odia + Gemma 4 31B)
curl -X POST https://taskmitra-jarvis-katha-studio.vercel.app/api/katha/brainstorm \
  -H "Content-Type: application/json" \
  -d '{"theme":"tiny river turtle","language_code":"od-IN","model":"gemma4"}'
```
