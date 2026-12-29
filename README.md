# TaskMitra JARVIS × Katha Studio

**Sarvam AI Year-End Hackathon · Track: `Resolution 05: Stop Procrastinating` · Sovereign Indic AI Workspace**

[![Track](https://img.shields.io/badge/Track-Resolution%2005%3A%20Stop%20Procrastinating-6EE7B7)](https://taskmitra-jarvis-katha-studio.vercel.app)
[![Release](https://img.shields.io/badge/Release-v3.0.0%20Shipped-E8A849)](https://github.com/Tatasuryasaipranav/taskmitra-jarvis-katha-studio/releases)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?logo=vercel)](https://taskmitra-jarvis-katha-studio.vercel.app)
[![Demo Video](https://img.shields.io/badge/Demo%20Video-YouTube-FF0000?logo=youtube&logoColor=white)](https://youtu.be/Dn-97DO-UZo)
[![CI](https://github.com/Tatasuryasaipranav/taskmitra-jarvis-katha-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/Tatasuryasaipranav/taskmitra-jarvis-katha-studio/actions/workflows/ci.yml)
[![Sarvam AI](https://img.shields.io/badge/Powered%20by-13%20Sarvam%20AI%20Products-E8A849)](https://docs.sarvam.ai)
[![Languages](https://img.shields.io/badge/Indian%20Languages-10%20%2B%20English-22D3EE)](#10-indian-languages--english-with-100-native-voices)
[![License: MIT](https://img.shields.io/badge/License-MIT-6EE7B7)](LICENSE)

> **Live App:** https://taskmitra-jarvis-katha-studio.vercel.app · **68s Demo Video:** https://youtu.be/Dn-97DO-UZo *(cloud mode: Focus Sprint coach, pre-seeded Katha Studio episode, Token Factory Story Spark, Sarvam Vision OCR, Dictate, Content Studio Dubbing, Prism Safety Gate & Sandbox; local Windows mode adds OS control for Notepad, clipboard, media & screenshots)*
>
> **Problem Solved:** Most people procrastinate on **two everyday friction points** — dense books/PDFs they never finish reading, and messy laptop chores. **TaskMitra Studio** combines **Katha Studio** (a cinema-gapless 48 kHz multi-voice Indic storytelling studio designed so babies, children, students, and grandparents hear sweet, natural, distinct voices with zero dead air) with **JARVIS Core** (a Tenglish/Hinglish/English Windows desktop agent guarded by a real-time **Sarvam Prism Safety Gate** and full **Undo Ledger**).

---

## 60-Second Judge Quick-Test Guide

1. **Instant Audio (0.2s wait):** Open [the live app](https://taskmitra-jarvis-katha-studio.vercel.app) and click **▶ Resume** — hear our pre-seeded 48 kHz cinema-gapless 3-voice episode immediately (`HTTP 206` stream, `176.1 ms → ~0 ms` turn gap).
2. **Stop Procrastinating (`Focus Sprint` tab):** Click **AI Exam (5 ch)** → **Plan My Focus Sprint** (`Ctrl+Enter`). Inspect the `sarvam-prism` risk diagnosis, **2-minute starter**, exact `120m` sprint math, spoken `bulbul:v4-flash` coach, live timer, **`Export`**, and **`I Fell Behind · Replan`** (progress persists across page reloads!).
3. **Dictate + Token Factory + Content Studio:** In **Katha Studio**, test **Paste Chapter → Dictate / Spark Story Ideas** (`gemma4`, `qwen38-27b`, `deepseekv4.1-flash-1214`), switch across **10 Indian languages (+ English)** including Malayalam & Odia, or click **Dub Studio**.
4. **Safety & Health:** Switch to **JARVIS Core** (16 allowlisted tools, zero shell exec, Prism Safety Gate, Undo Ledger), or click **Audit OK** in the top bar (**7/7 checks passing**).

---

## Demo & Screenshots

**Watch the 68-second v2 demo (Focus Sprint + Katha Studio + JARVIS Core + benchmarks):** https://youtu.be/Dn-97DO-UZo

[![Watch TaskMitra JARVIS x Katha Studio Demo](docs/screenshots/focus_sprint.png)](https://youtu.be/Dn-97DO-UZo)

| Focus Sprint (`Resolution 05` · 105B + Prism + Bulbul) | Katha Studio Theater (13 Products · Dictate · Dub Studio) | JARVIS Core (Prism Safety Gate · Undo Ledger) |
| --- | --- | --- |
| ![Focus Sprint Execution Coach](docs/screenshots/focus_sprint.png) | ![Katha Studio Theater](docs/screenshots/katha_studio.png) | ![JARVIS Core HUD](docs/screenshots/jarvis_core.png) |

---

## Architecture

```mermaid
flowchart LR
    U[User · Voice / Text / PDF / Photos] --> KS[Katha Studio]
    U --> JC[JARVIS Core]

    subgraph Council["Sarvam 3-Agent Council + Token Factory + Dictate + Dubbing"]
      DI["Voice Dictation\ndictate-v1"]
      TF["Story Spark\nToken Factory\n(Gemma 4 / Qwen 3.8 / DeepSeek V4.1)"]
      D["Director Agent\nsarvam-105b"]
      SC["Sweetness Critic\nsarvam-prism"]
      VC["Voice Companion\nsaaras:v4 + 105b-conversations + v4-flash"]
      CS["Content Studio\nDubbing + SRT Export"]
    end

    KS --> DI --> TF
    KS --> V["Multi-page OCR\nsarvam-vision"]
    KS --> M["Colloquial Adaptation\nmayura:v1"]
    TF --> D --> SC --> TTS["48 kHz Synthesis\nbulbul:v4-flash / v4-pro\n+ Pronunciation Dict + Voice Clone"]
    TTS --> AM["Cinema Gapless Master\nffmpeg + numpy (30ms crossfade)"]
    AM --> P["Single Continuous Stream\nHTTP 206 Seeking + Live Subtitles"]
    AM --> CS
    KS --> VC

    JC --> STT["saaras:v4"] --> PL["sarvam-105b Planner"] --> PG["sarvam-prism Safety Gate"]
    PG -->|Safe| OS["16 Allowlisted OS Tools + Undo Ledger"]
    PG -->|Dangerous| AP["Human Approve / Cancel"]
    PL -->|create_audio_drama| KS
```

---

## 13 Live Sarvam AI Products Integrated *(SARVAM_API_KEY only)*

| # | Product / Model | Role in TaskMitra Studio |
| --- | --- | --- |
| 1 | **`bulbul:v4-flash`** | Natural, sweet **48 kHz** multi-voice storytelling (`temperature=0.55`, `pace=0.98–1.00`, `loudness=1.00`, `enable_preprocessing=True`) & 24 kHz Voice Companion streaming |
| 2 | **`bulbul:v4-pro`** *(early access)* | Expressive multi-voice audio drama mode with gentle emotion tags |
| 3 | **`sarvam-prism`** | **Sweetness & Baby-Safety Critic Gate** (screens every dialogue line and auto-softens harsh text) + **OS Safety Gate** (hard-stops destructive actions) + chapter mood analysis |
| 4 | **`sarvam-105b`** | Multi-act story director, seed expansion, dynamic 3-voice casting, gentle rewrites, quiz generation & multi-step OS planner |
| 5 | **`sarvam-105b-conversations`** | In-character **Pause & Ask** Voice Companion & natural spoken status reports |
| 6 | **`saaras:v4`** | Code-mixed voice command STT & voice interruption Q&A STT |
| 7 | **`sarvam-vision`** (`document_intelligence`) | Multi-photo / multi-page PDF book OCR (`Faithful Original Story` mode) + desktop screenshot OCR |
| 8 | **`mayura:v1`** | Modern colloquial cross-language story adaptation & clipboard translation |
| 9 | **`pronunciation-dictionary`** | Custom Indic character & term pronunciations (`dict_id`) |
| 10 | **`instant-voice-cloning`** *(beta)* | Optional Mom/Grandma cloned voice narration (with explicit consent checkbox) |
| 11 | **`token-factory`** *(open-weight)* | **Story Spark** brainstormer letting users switch between **`gemma4`** (Gemma 4 31B), **`qwen38-27b`** (Qwen 3.8 27B), and **`deepseekv4.1-flash-1214`** (DeepSeek V4.1 Flash) on the same Sarvam API key |
| 12 | **`dictate-v1`** *(Sarvam Dictate)* | Filler-free voice-to-story-script dictation (`POST /api/katha/dictate`) — removes `"um"`/`"uh"`, polishes punctuation, and handles Indic code-mix |
| 13 | **`content-studio-dubbing`** *(Content Studio API)* | Multi-language episode MP3 + `.srt` subtitle dubbing via `client.dubbing` (`POST /api/katha/episodes/{id}/dub` & `GET /api/katha/dub/{job_id}`) |

### Optional Hosted Platform Bridges *(Honest Status)*

- **Voice Agents (`Samvaad`)**: Built-in **Pause & Ask** Voice Companion already runs the self-hosted Listen → Think → Speak stack (`saaras:v4` → `sarvam-105b-conversations` → `bulbul:v4-flash`), plus [`samvaad_bridge.py`](samvaad_bridge.py) & `GET /api/katha/voice-agent/samvaad` detect `sarvam-conv-ai-sdk` + `SAMVAAD_*` env credentials when connecting a hosted phone/web widget.
- **Indus Cowork**: Hosted agentic workspace (no Python REST API). Ready-to-run daily repo-audit workflow spec lives in [`docs/COWORK_AND_SAMVAAD.md`](docs/COWORK_AND_SAMVAAD.md).

---

## Cinema-Gapless Multi-Voice Mastering Benchmarks

Raw TTS clips contain **115–262 ms** of leading/trailing silence, and swapping `<audio src>` per line adds extra browser delay. [`audio_master.py`](audio_master.py) trims silence via adaptive RMS windowing (`25 ms` breath cushion + `10 ms` raised-cosine fades), balances all 3 voices, overlaps speaker turns with a **`30 ms` equal-power crossfade**, and encodes one **48 kHz CBR `128 kbps` MP3 with Xing header** plus sample-accurate `start_sec` / `end_sec` timestamps for instant `HTTP 206` seeking:

| Episode | Lines | Raw → Mastered | Dead Air Trimmed | Turn Gap Before → After |
| --- | --- | --- | --- | --- |
| `1-the-1-rule-better-ever-264e21` | 43 | `352.94 s → 346.25 s` | `6.69 s` | `126.7 ms` avg (`204 ms` max) → **`~0 ms`** |
| `story-2b321c` | 44 | `345.02 s → 338.74 s` | `6.28 s` | `114.6 ms` avg (`160 ms` max) → **`~0 ms`** |
| `the-two-cute-little-cats-ce0cde` | 8 | `71.50 s → 69.89 s` | `1.61 s` | `176.1 ms` avg (`262 ms` max) → **`~0 ms`** |
| `tomato-lady-finger-chili-9d4522` | 8 | `86.44 s → 85.11 s` | `1.33 s` | `142.7 ms` avg (`178 ms` max) → **`~0 ms`** |
| `the-sunshine-curry-festi-da52d3` | 8 | `58.34 s → 57.16 s` | `1.18 s` | `120.3 ms` avg (`160 ms` max) → **`~0 ms`** |
| `the-vegetable-festival-86d50e` | 8 | `66.72 s → 65.59 s` | `1.12 s` | `117.0 ms` avg (`162 ms` max) → **`~0 ms`** |

*(Live E2E PCM verification confirmed average quiet time inside each 200 ms turn window is only **12.9–17.1 ms**.)*

---

## 10 Indian Languages + English with 100% Native Voices

| Language | Code | Native Highlight Cast (Auditioned / Live-Verified) |
| --- | --- | --- |
| Telugu | `te-IN` | `sravani_te_companion`, `mounika_te_narration`, `bindu_te_customer`, `lavanya_te_narration`, `charan_te_companion`, `chiranjeevi_te_stories`, `venkat_te_narration`, `pooja_te_conversation` |
| Hindi | `hi-IN` | `roopa_hi_companion`, `suman_hi_companion`, `ratan_hi_latenight_warm`, `ritu_hi_kids`, `chhavi_hi_kids` |
| Tamil | `ta-IN` | `nila_ta_customer`, `meenakshi_ta_narration`, `thenmozhi_ta_customer`, `vijay_ta_narration` |
| Kannada | `kn-IN` | `sahana_kn_customer`, `hamsa_kn_narration`, `spoorthi_kn_customer`, `prajwal_kn_narration` |
| Malayalam | `ml-IN` | `anagha_ml_companion`, `nimisha_ml_companion`, `midhun_ml_companion`, `sreejith_ml_customer` |
| Odia | `od-IN` (`or-IN` in dubbing) | `rashmita_or_companion`, `barsha_or_stories`, `debasish_or_narration`, `niranjan_or_companion`, `manas_or_customer`, `soumya_or_stories` |
| Marathi | `mr-IN` | `ishita_mr_conversational`, `mrunal_mr_narration`, `rupali_mr_stories`, `soham_mr_narration` |
| Bengali | `bn-IN` | `roopa_bn_conversational`, `arnab_bn_conversation` |
| Gujarati | `gu-IN` | `pooja_gu_conversational`, `pooja_gu_customer`, `bhavik_gu_conversation` |
| Punjabi | `pa-IN` | `harpreet_pa_narration`, `jaspal_pa_banking`, `anand_pa_conversation` |
| English (IN) | `en-IN` | `aparna_en_companion`, `chandrika_en_stories`, `shubh_en_narration_gentle`, `nupur_en_kids` |

---

## Key Features

- **Focus Sprint (`Resolution 05: Stop Procrastinating`)**
  - Breaks any dreaded goal (e.g. *"AI exam tomorrow, 5 chapters to study"*) into a **2-minute anti-paralysis starter** + realistic timed sprints (`sarvam-105b` **267 ms** planner) with **`sarvam-prism` procrastination barrier & risk scoring**.
  - Live **Pomodoro countdown timer** with Web Audio chime, **48 kHz `bulbul:v4-flash` zero-guilt spoken coach** in 10 Indian languages (+ English), **`I Fell Behind · Replan`** dynamic compression, and 1-click **`Turn into Katha Study Recap`** bridge!
- **Katha Studio**
  - **Pre-loaded featured 48 kHz gapless episode** on Vercel cold starts so first-time visitors hear real 3-voice Indic audio in **0.2 seconds**.
  - Starter stories, short seed expansion (e.g. `"two cats"`, `"tomato, lady's finger and chili"`), full pasted chapters, and **multi-photo / PDF Sarvam Vision OCR** (`Faithful Original Story` mode).
  - **Sarvam Dictate (`dictate-v1`)**: speak story ideas naturally and get clean, filler-free text right into the editor.
  - **Token Factory Story Spark** (`gemma4`, `qwen38-27b`, `deepseekv4.1-flash-1214`) to generate 3 fresh bedtime/study ideas in 1 click.
  - **Content Studio Dubbing (`client.dubbing`)**: send any finished episode MP3 to Sarvam Content Studio for cross-language audio + `.srt` subtitle dubbing.
  - **Sweetness Gate (`sarvam-prism`)** screening every line for gentle baby-safe wording before audio rendering.
  - **10–15 minute progressive multi-Act episodes** (`quick`, `short`, `full`, `grand`) with **unmuted direct `<audio controls>`**, **`⏮ Play from Start`**, **`▶ Resume` / `❚❚ Pause`**, live canvas waveform, and Web Audio ambient soundscapes (Rain, Night Forest, Library).
  - **Pause & Ask** interactive Voice Companion (`saaras:v4 → sarvam-105b-conversations → bulbul:v4-flash`) + 2-question retention quiz & XP streak.
- **JARVIS Core**
  - 16 allowlisted Windows OS tools + **Sarvam Prism Safety Gate** (evaluates each planned tool independently before execution) + **Undo Ledger** (auto-prunes empty category folders).
  - Seamless bridge: *"Turn The 1% Rule into a Hindi Two-Host Podcast in Katha Studio"* directs the episode and opens it automatically.
- **24-Hour Internal Health Audit** (`internal_audit.py`)
  - 7 automated integrity checks (`sarvam_api_key`, `static_assets`, `library_json`, `episode_audio_files`, `jarvis_state`, `gapless_audio_master`, `disk_space`) accessible from the top-bar **Audit OK** modal.

---

## Quick Start (Local Windows — Full OS + Studio Mode)

```powershell
git clone https://github.com/Tatasuryasaipranav/taskmitra-jarvis-katha-studio.git
cd taskmitra-jarvis-katha-studio
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create `.env` (already gitignored — never commit keys):
```env
SARVAM_API_KEY=your_sarvam_api_key_here
```

Run the server:
```powershell
.\venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**.

Run the deterministic integrity test suite:
```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Cloud Deployment (Vercel)

Deployed on **Vercel Fluid Compute** (Python 3.12, `maxDuration: 300s`, `HTTP 206` MP3 streaming past the 4.5 MB body cap, writable `/tmp` storage, and cloud-safe OS tool guards). Set `SARVAM_API_KEY` as a **Sensitive** environment variable in Vercel Project Settings.

---

## Documentation

| Doc | Contents |
| --- | --- |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System diagram, cinema-gapless DSP math, Vercel vs local runtime & security design |
| [`docs/API.md`](docs/API.md) | Complete REST API reference for every endpoint + `curl` examples |
| [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) | Live 4-model latency benchmark (`sarvam-105b`: **`267 ms`**!) & gapless audio table |
| [`docs/COWORK_AND_SAMVAAD.md`](docs/COWORK_AND_SAMVAAD.md) | Optional hosted **Samvaad Voice Agents** & **Indus Cowork** setup playbooks |
| [`CHANGELOG.md`](CHANGELOG.md) | Day 1 → Day 3 hackathon engineering log with commit hashes |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Setup guide, native-voice rules & verification checklist |
| [`SECURITY.md`](SECURITY.md) | Threat controls, upload limits & vulnerability disclosure |
| [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) | Community standards |
| [`.env.example`](.env.example) | Safe environment variable template |
| [`LICENSE`](LICENSE) | MIT License |

---

## Verified Sarvam SDK / API Engineering Findings

1. `client.pronunciation_dictionary.list()` returns plain string IDs (`['p_8a3d953d']`) instead of objects.
2. `sarvam-105b` defaults to reasoning ON when `reasoning_effort=None` — pass `reasoning_effort="none"` for reliable structured JSON output.
3. `bulbul:v4-pro` in `sarvamai==0.1.54a1` requires `language_code` rather than `target_language_code`.
4. `mayura:v1` can invert Telugu kinship pronouns (e.g. `మీ నాన్నకు` → `"my father"`).
5. `kunal_hi_kids` persona renders with a deep adult register rather than a child-like voice during Hindi storytelling — replaced with `ritu_hi_kids` / `chhavi_hi_kids`.
6. Content Studio Dubbing (`client.dubbing`) expects ISO `or-IN` for Odia while Bulbul TTS and Mayura Translate expect `od-IN` — `_dub_lang_code()` maps both automatically.

---

*Built for the **Sarvam AI Year-End Hackathon (Dec 25 – Dec 30, 2026)** · Primary Track: **`Resolution 05: Stop Procrastinating`** (also integrates early-access `bulbul:v4-pro` & beta `instant-voice-cloning` with 6 verified SDK/API findings) · Uses `SARVAM_API_KEY` exclusively.*
