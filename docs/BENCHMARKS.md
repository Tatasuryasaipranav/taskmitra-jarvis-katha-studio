# Live Benchmarks — TaskMitra JARVIS × Katha Studio

All metrics below were measured directly against the live **Sarvam AI API** and local mastered **48 kHz** episode files inside this repository.

---

## 1. Structured Task-Breakdown Latency & JSON Reliability (Dec 27, 2026)

Prompt: *`Break "Study 3 chapters of Python before 8 PM" into 3 short JSON tasks: {"tasks":[{"title":string,"minutes":int}]}`* (`response_format={"type": "json_object"}`, `max_tokens=250`).

| Model | `reasoning_effort` | Latency | Valid JSON | Tasks Returned | Total Tokens |
| --- | --- | :---: | :---: | :---: | :---: |
| **`sarvam-105b`** | `"none"` | **`267 ms`** | Yes | 3 | 88 |
| **`qwen38-27b`** *(Token Factory)* | `"none"` | `410 ms` | Yes | 3 | 138 |
| **`deepseekv4.1-flash-1214`** *(Token Factory)* | `"none"` | `462 ms` | Yes | 3 | 103 |
| **`gemma4`** *(Token Factory)* | default | `969 ms` | Yes | 3 | 87 |

**Takeaway:** With `reasoning_effort="none"`, **`sarvam-105b`** is **3.6× faster** than `gemma4` and uses **36% fewer tokens** than `qwen38-27b` — making it our default engine for **Focus Sprint** execution planning, **Katha Studio** script direction, and **JARVIS Core** tool planning, while Token Factory models give users creative diversity in **Story Spark**.

---

## 2. Cinema-Gapless Multi-Voice Mastering (`audio_master.py`)

Adaptive RMS silence trim (`25 ms` breath cushion + `10 ms` raised-cosine edge fades) + soft RMS leveling (`-1.0 dBFS` ceiling) + **`30 ms` equal-power crossfade** + single **48 kHz CBR `128 kbps` MP3** with Xing header:

| Episode | Lines | Raw → Mastered | Dead Air Trimmed | Turn Gap Before → After |
| --- | :---: | :---: | :---: | :---: |
| `1-the-1-rule-better-ever-264e21` | 43 | `352.94 s → 346.25 s` | `6.69 s` | `126.7 ms` avg (`204 ms` max) → **`~0 ms`** |
| `story-2b321c` | 44 | `345.02 s → 338.74 s` | `6.28 s` | `114.6 ms` avg (`160 ms` max) → **`~0 ms`** |
| `the-two-cute-little-cats-ce0cde` *(Featured)* | 8 | `71.50 s → 69.89 s` | `1.61 s` | `176.1 ms` avg (`262 ms` max) → **`~0 ms`** |
| `tomato-lady-finger-chili-9d4522` | 8 | `86.44 s → 85.11 s` | `1.33 s` | `142.7 ms` avg (`178 ms` max) → **`~0 ms`** |
| `the-sunshine-curry-festi-da52d3` | 8 | `58.34 s → 57.16 s` | `1.18 s` | `120.3 ms` avg (`160 ms` max) → **`~0 ms`** |
| `the-vegetable-festival-86d50e` | 8 | `66.72 s → 65.59 s` | `1.12 s` | `117.0 ms` avg (`162 ms` max) → **`~0 ms`** |

*(PCM boundary check verified average quiet time inside every 200 ms turn window is **12.9–17.1 ms**.)*
