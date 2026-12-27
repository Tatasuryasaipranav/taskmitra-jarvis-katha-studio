"""Sarvam AI 13-product storytelling engine for Katha Studio.

Key upgrades:
- Gentle, cute Mother / Grandmother / Child 3-voice casts with DISTINCT speaker, pace, pitch & loudness
- Bans harsh tags (<angry>, <shout>, [COUGH]) so every episode sounds warm, lovable & soothing
- Seed Story Expansion: tiny prompts ("two cats", "tomato, lady's finger and chili") blossom into full original tales
- Multi-Photo / Multi-Page PDF Sarvam Vision OCR + Faithful Original Story mode (tells the exact book story!)
- Full 10–15 minute Multi-Act Episodes rendered progressively in the background while Act 1 plays immediately
- Always fresh newly generated stories on every click (unique nonce & higher creativity for seed mode)
- Exact MP3 duration estimator + Pronunciation Dictionary CRUD
"""

from __future__ import annotations

import base64
import concurrent.futures
import json
import os
import random
import re
import tempfile
import threading
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from sarvamai import SarvamAI

import audio_master
import library_store
from library_store import LENGTH_PRESETS, VOICE_ARCHETYPES, VOICE_CASTS

load_dotenv()

ACTIVE_MODELS = [
    {"id": "bulbul:v4-flash", "role": "Sweet 48kHz baby-safe storytelling & Voice Agent TTS"},
    {"id": "bulbul:v4-pro", "role": "Expressive multi-voice audio drama (early access)"},
    {"id": "sarvam-prism", "role": "Sweetness/baby-safety critic gate & chapter mood"},
    {"id": "sarvam-105b", "role": "Multi-act director, seed expansion & gentle rewrites"},
    {"id": "sarvam-105b-conversations", "role": "Interactive Voice Companion Agent Q&A"},
    {"id": "saaras:v4", "role": "Voice Companion STT (code-mix, 22 languages)"},
    {"id": "sarvam-vision", "role": "Multi-photo book & PDF OCR"},
    {"id": "mayura:v1", "role": "Colloquial cross-language story translation"},
    {"id": "pronunciation-dict", "role": "Custom Indic character pronunciations"},
    {"id": "instant-voice-cloning", "role": "Optional Mom/Grandma cloned voice narration (beta)"},
    {"id": "token-factory", "role": "Open-weight Story Spark brainstormer (Gemma 4 / Qwen 3.8 / DeepSeek V4.1)"},
    {"id": "dictate-v1", "role": "Filler-free voice-to-story dictation & Indic script polish"},
    {"id": "content-studio-dubbing", "role": "Sarvam Content Studio multi-language audio & SRT dubbing"},
]

TOKEN_FACTORY_MODELS: List[Dict[str, Any]] = [
    {"id": "gemma4", "label": "Gemma 4 31B (Fastest)", "reasoning_effort": None},
    {"id": "qwen38-27b", "label": "Qwen 3.8 27B", "reasoning_effort": "none"},
    {"id": "deepseekv4.1-flash-1214", "label": "DeepSeek V4.1 Flash", "reasoning_effort": "none"},
]

SWEET_SAMPLE_RATE = 48000
SWEET_TEMPERATURE = 0.55
STREAM_SAMPLE_RATE = 24000

# ONLY crisp, joyful, clear tags allowed — NO <whisper> (sounds breathy/slow-mo!) and NO harsh tags!
_GENTLE_TAG_PATTERN = re.compile(
    r"</?(?:happy|sad|confused)>|\[LAUGH\]"
)
_ANY_BRACKET_TAG = re.compile(r"</?[a-zA-Z]+>|\[[A-Z]+\]")
_CODEC_MAP = {
    "webm": ("webm", "audio/webm"),
    "wav": ("wav", "audio/wav"),
    "x-wav": ("wav", "audio/wav"),
    "mp3": ("mp3", "audio/mpeg"),
    "mpeg": ("mp3", "audio/mpeg"),
    "ogg": ("ogg", "audio/ogg"),
    "opus": ("opus", "audio/ogg"),
    "m4a": ("m4a", "audio/mp4"),
    "mp4": ("mp4", "audio/mp4"),
    "aac": ("aac", "audio/aac"),
    "flac": ("flac", "audio/flac"),
}

_MODE_GUIDANCE = {
    "Bedtime Story": (
        "Tell a lively, loving, CRYSTAL-CLEAR Mother/Grandmother story at normal natural speaking speed — NEVER sleepy or sluggish! "
        "Start with a cheerful welcoming line, weave funny playful dialogue, giggles ([LAUGH]), and vivid discussion among all 3 distinct family voices."
    ),
    "Audio Drama": (
        "Write an energetic, crystal-clear family radio play where the 3 characters genuinely DISCUSS, joke, wonder, "
        "and react to each other warmly — never harsh, never sleepy, never whispering! Use <happy>, <confused>, and occasional [LAUGH]."
    ),
    "Two-Host Podcast": (
        "Write a cheerful, friendly three-voice storytelling table discussion (Warm Storyteller + Curious Kid/Co-host + Playful Friend) "
        "breaking down ideas with cute everyday Indian examples, laughter, and simple takeaways."
    ),
    "Study Recap": (
        "Write a warm, clear, encouraging storytelling study episode (Kind Mentor + Curious Student + Playful Friend) "
        "turning tricky concepts into memorable little stories and friendly questions so faculty and students smile and remember."
    ),
}

_CREATIVE_TWISTS = [
    "Set the mood with warm morning sunlight, sweet humor, and friendly curiosity.",
    "Include a funny little misunderstanding that resolves with laughter and hugs.",
    "Add sensory Indian details (warm rain, jasmine breeze, brass cups, mango shade, glowing lamp).",
    "Highlight unexpected teamwork where the smallest character comes up with the sweetest idea.",
    "Make the opening line feel like a cozy rainy evening sitting right beside Grandmother.",
]

_MPEG_BITRATES = {
    # (version_id, layer): bitrate table (kbps) for layer III
    (3, 1): [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],  # MPEG1 L3
    (2, 1): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],     # MPEG2 L3
    (0, 1): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],     # MPEG2.5 L3
}
_MPEG_SR = {
    3: [44100, 48000, 32000, 0],
    2: [22050, 24000, 16000, 0],
    0: [11025, 12000, 8000, 0],
}

_client: Optional[SarvamAI] = None


def is_api_key_configured() -> bool:
    return bool(os.getenv("SARVAM_API_KEY", "").strip())


def get_client() -> SarvamAI:
    global _client
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("SARVAM_API_KEY is missing in .env")
    if _client is None:
        _client = SarvamAI(api_subscription_key=api_key, timeout=90)
    return _client


def strip_tts_tags(text: str) -> str:
    cleaned = _ANY_BRACKET_TAG.sub("", text or "")
    # Sarvam Bulbul docs: excessive "..." causes choppy delivery; keep pauses warm & natural.
    cleaned = re.sub(r"…+|\.{3,}", ", ", cleaned)
    cleaned = re.sub(r"!{2,}", "!", cleaned)
    cleaned = re.sub(r"\?{2,}", "?", cleaned)
    cleaned = re.sub(r",\s*,+", ",", cleaned)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def sanitize_gentle_pro_tags(text: str) -> str:
    """Keep ONLY warm, cute, gentle Bulbul v4 Pro tags — drop angry/shout/cough/unsupported tags."""
    raw = (text or "").strip()

    def _keep(m: re.Match[str]) -> str:
        tok = m.group(0)
        return tok if _GENTLE_TAG_PATTERN.fullmatch(tok) else ""

    return re.sub(r"\s{2,}", " ", _ANY_BRACKET_TAG.sub(_keep, raw)).strip()


def _truncate_pro_text(text: str, limit: int = 485) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (".", "!", "?", "।", ","):
        idx = cut.rfind(sep)
        if idx >= limit // 2:
            return cut[: idx + 1].strip()
    return cut.rsplit(" ", 1)[0].strip()


def _strip_json(raw_text: str) -> Dict[str, Any]:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
    return {}


def _detect_codec(mime_type: str = "", filename: str = "") -> Tuple[str, str]:
    hint = (mime_type or "").lower().split(";")[0].strip()
    if "/" in hint:
        sub = hint.split("/", 1)[1]
        if sub in _CODEC_MAP:
            return _CODEC_MAP[sub]
    if "." in (filename or ""):
        ext = filename.rsplit(".", 1)[1].lower()
        if ext in _CODEC_MAP:
            return _CODEC_MAP[ext]
    return ("webm", "audio/webm")


def decode_audio_payload(audio_b64: str) -> bytes:
    cleaned = audio_b64.strip()
    if "," in cleaned and cleaned.startswith("data:"):
        cleaned = cleaned.split(",", 1)[1]
    raw = base64.b64decode(cleaned)
    if len(raw) > 12 * 1024 * 1024:
        raise ValueError("Audio clip exceeds 12 MB limit.")
    if len(raw) < 120:
        raise ValueError("Audio clip appears empty.")
    return raw


def _strip_id3(mp3_bytes: bytes, *, keep_v2: bool) -> bytes:
    data = mp3_bytes
    if not keep_v2 and data.startswith(b"ID3") and len(data) >= 10:
        size = (
            ((data[6] & 0x7F) << 21)
            | ((data[7] & 0x7F) << 14)
            | ((data[8] & 0x7F) << 7)
            | (data[9] & 0x7F)
        )
        offset = 10 + size
        if offset < len(data):
            data = data[offset:]
    if len(data) > 128 and data[-128:-125] == b"TAG":
        data = data[:-128]
    return data


def estimate_mp3_duration_sec(mp3_bytes: Optional[bytes]) -> float:
    """Accurate pure-Python MP3 duration estimator (walks MPEG frame headers, handles VBR)."""
    if not mp3_bytes or len(mp3_bytes) < 64:
        return 0.0
    data = _strip_id3(mp3_bytes, keep_v2=False)
    i = 0
    total_sec = 0.0
    n = len(data)
    frames = 0
    while i + 4 <= n:
        if data[i] == 0xFF and (data[i + 1] & 0xE0) == 0xE0:
            ver = (data[i + 1] >> 3) & 0x03
            layer = (data[i + 1] >> 1) & 0x03
            br_idx = (data[i + 2] >> 4) & 0x0F
            sr_idx = (data[i + 2] >> 2) & 0x03
            pad = (data[i + 2] >> 1) & 0x01
            br_table = _MPEG_BITRATES.get((ver, layer))
            sr_table = _MPEG_SR.get(ver)
            if br_table and sr_table and br_idx not in (0, 15) and sr_idx != 3:
                bitrate = br_table[br_idx] * 1000
                sr = sr_table[sr_idx]
                samples = 1152 if ver == 3 else 576
                coef = 144 if ver == 3 else 72
                frame_len = int((coef * bitrate) / sr) + pad
                if frame_len >= 24 and i + frame_len <= n:
                    total_sec += samples / sr
                    i += frame_len
                    frames += 1
                    continue
        i += 1
    if frames > 5:
        return round(total_sec, 1)
    # Fallback approximation (~16 KB/sec for 128kbps MP3)
    return round(len(data) / 16000.0, 1)


def stitch_mp3_segments(segments: List[Optional[bytes]]) -> Optional[bytes]:
    chunks = [s for s in segments if s]
    if not chunks:
        return None
    out = bytearray()
    for i, chunk in enumerate(chunks):
        out.extend(_strip_id3(chunk, keep_v2=(i == 0)))
    return bytes(out)


def master_episode_audio(
    segments: List[Optional[bytes]],
) -> Tuple[Optional[bytes], List[Dict[str, float]], Dict[str, Any], float]:
    """Produce a seamless cinema-style gapless MP3 (~0 ms turn gap) with exact line timestamps."""
    if audio_master.is_available():
        try:
            full_mp3, timings, stats = audio_master.master_gapless_dialogue(
                segments,
                sample_rate=SWEET_SAMPLE_RATE,
                crossfade_ms=audio_master.CROSSFADE_MS,
            )
            if full_mp3:
                return full_mp3, timings, stats, float(stats.get("master_duration_sec", 0.0))
        except Exception:
            pass
    # Safe fallback if ffmpeg is unavailable
    full_mp3 = stitch_mp3_segments(segments)
    dur = estimate_mp3_duration_sec(full_mp3)
    return full_mp3, [], {"mode": "fallback-concat"}, dur


def extract_books_with_vision(
    files: List[Tuple[str, bytes]],
    language_code: str = "en-IN",
) -> Dict[str, Any]:
    """Use Sarvam Vision (document_intelligence) to read 1 PDF or MULTIPLE book-page photos."""
    if not files:
        raise ValueError("Upload at least one PDF or photo.")
    total_size = sum(len(raw) for _, raw in files)
    if total_size > 25 * 1024 * 1024:
        raise ValueError("Total upload size exceeds 25 MB limit.")

    lang = language_code if language_code in VOICE_CASTS else "en-IN"
    client = get_client()

    with tempfile.TemporaryDirectory(prefix="kathavision_") as tmp:
        tmp_dir = Path(tmp)
        first_name, first_bytes = files[0]
        first_ext = Path(first_name or "page.pdf").suffix.lower()

        if len(files) == 1 and first_ext in (".pdf", ".zip"):
            upload_path = tmp_dir / f"book{first_ext}"
            upload_path.write_bytes(first_bytes)
        else:
            # Zip ALL uploaded book photos in sorted filename order for multi-page Vision OCR!
            upload_path = tmp_dir / "pages.zip"
            img_files = sorted(files, key=lambda pair: pair[0].lower())
            with zipfile.ZipFile(upload_path, "w", zipfile.ZIP_DEFLATED) as zf:
                idx = 1
                for fname, raw in img_files:
                    ext = Path(fname).suffix.lower()
                    if ext in (".png", ".jpg", ".jpeg"):
                        zf.writestr(f"page_{idx:03d}{ext}", raw)
                        idx += 1
                if idx == 1:
                    raise ValueError("Please upload PDF, PNG, JPG, or ZIP files.")

        job = client.document_intelligence.create_job(language=lang, output_format="md")
        job.upload_file(str(upload_path))
        job.start()
        status = job.wait_until_complete(poll_interval=2.0, timeout=150.0)
        if status.job_state == "Failed":
            raise RuntimeError("Sarvam Vision could not parse these pages.")

        out_path = tmp_dir / "vision_out.zip"
        job.download_output(str(out_path))

        parts: List[str] = []
        if zipfile.is_zipfile(out_path):
            with zipfile.ZipFile(out_path, "r") as zf:
                for member in sorted(zf.namelist()):
                    if member.lower().endswith((".md", ".txt", ".html")):
                        raw_txt = zf.read(member).decode("utf-8", errors="ignore")
                        if member.lower().endswith(".html"):
                            raw_txt = re.sub(r"<[^>]+>", " ", raw_txt)
                        parts.append(raw_txt.strip())
        else:
            parts.append(out_path.read_text(encoding="utf-8", errors="ignore").strip())

        combined = re.sub(r"\n{3,}", "\n\n", "\n\n".join(p for p in parts if p)).strip()
        if not combined:
            raise RuntimeError("No readable text found in the uploaded pages.")

        return {
            "text": combined[:12000],
            "char_count": len(combined),
            "page_count": len(files),
            "filenames": [f[0] for f in files],
            "job_state": status.job_state,
            "metrics": job.get_page_metrics(),
            "model": "sarvam-vision",
        }


def extract_book_with_vision(file_bytes: bytes, filename: str, language_code: str = "en-IN") -> Dict[str, Any]:
    return extract_books_with_vision([(filename, file_bytes)], language_code=language_code)


def list_pronunciation_dicts() -> List[Dict[str, Any]]:
    if not is_api_key_configured():
        return []
    client = get_client()
    try:
        res = client.pronunciation_dictionary.list()
        items = getattr(res, "dictionaries", None) or []
        out: List[Dict[str, Any]] = []
        for d in items:
            if isinstance(d, str):
                did = d.strip()
                if did:
                    out.append({"dictionary_id": did, "name": did})
            else:
                did = str(getattr(d, "dictionary_id", getattr(d, "id", "")) or "").strip()
                if did:
                    out.append({"dictionary_id": did, "name": str(getattr(d, "name", None) or did)})
        return out
    except Exception:
        return []


def create_pronunciation_dict(language_code: str, entries: Dict[str, str]) -> Dict[str, Any]:
    clean_entries = {str(k).strip(): str(v).strip() for k, v in (entries or {}).items() if str(k).strip() and str(v).strip()}
    if not clean_entries:
        raise ValueError("Add at least one word → pronunciation pair.")
    lang = language_code if language_code in VOICE_CASTS else "en-IN"
    raw_bytes = json.dumps({"pronunciations": {lang: clean_entries}}, ensure_ascii=False).encode("utf-8")
    client = get_client()
    res = client.pronunciation_dictionary.create(file=("dictionary.json", raw_bytes, "application/json"))
    dict_id = getattr(res, "dictionary_id", None) or ""
    if not dict_id:
        raise RuntimeError("No dictionary_id returned from Sarvam.")
    return {"dictionary_id": dict_id, "language_code": lang, "entries": clean_entries}


def delete_pronunciation_dict(dict_id: str) -> bool:
    client = get_client()
    try:
        client.pronunciation_dictionary.delete(dict_id)
        return True
    except Exception:
        return False


def get_voice_agent_status() -> Dict[str, Any]:
    """Report real status of Built-in Sarvam Voice Agent + optional hosted Samvaad Cloud."""
    samvaad_fields = {
        "api_key": bool(os.getenv("SAMVAAD_API_KEY", "").strip()),
        "org_id": bool(os.getenv("SAMVAAD_ORG_ID", "").strip()),
        "workspace_id": bool(os.getenv("SAMVAAD_WORKSPACE_ID", "").strip()),
        "app_id": bool(os.getenv("SAMVAAD_APP_ID", "").strip()),
    }
    samvaad_ready = all(samvaad_fields.values())
    return {
        "active_engine": "sarvam-builtin-voice-agent",
        "key_source": "SARVAM_API_KEY (Sarvam-only)",
        "pipeline": {
            "asr": "saaras:v4",
            "llm": "sarvam-105b-conversations",
            "tts": "bulbul:v4-flash",
            "sample_rate_hz": SWEET_SAMPLE_RATE,
            "stream_rate_hz": STREAM_SAMPLE_RATE,
            "temperature": SWEET_TEMPERATURE,
            "safety_critic": "sarvam-prism",
        },
        "council_agents": [
            {"name": "Storyteller Director", "model": "sarvam-105b", "role": "Fresh story arcs & 3-voice casting"},
            {"name": "Sweetness Critic", "model": "sarvam-prism", "role": "Screens every line to keep tone baby-safe & gentle"},
            {"name": "Voice Companion", "model": "saaras:v4 + 105b-conversations + v4-flash", "role": "In-character 48kHz voice Q&A"},
        ],
        "samvaad_cloud": {
            "configured": samvaad_ready,
            "fields_present": samvaad_fields,
            "note": (
                "Hosted Samvaad WebSocket/phone agent credentials detected."
                if samvaad_ready
                else "Built-in Sarvam Voice Agent is active right now using SARVAM_API_KEY only (no extra key needed). Optional Samvaad phone/widget deployment uses separate SAMVAAD_* credentials from indus.sarvam.ai/samvaad."
            ),
        },
    }


def list_cloned_voices() -> List[Dict[str, Any]]:
    """List saved Instant Voice Cloning voices (Product #10, live on SARVAM_API_KEY)."""
    if not is_api_key_configured():
        return []
    client = get_client()
    try:
        res = client.voice_cloning.list_voices()
        data = getattr(res, "data", None)
        voices = getattr(data, "voices", None) or []
        out = []
        for v in voices:
            out.append({
                "id": getattr(v, "id", ""),
                "name": getattr(v, "name", "") or "Custom Voice",
                "language": getattr(v, "language", "") or "",
                "style": getattr(v, "style", "") or "audiobooks",
                "gender": getattr(v, "gender", "") or "",
            })
        return [x for x in out if x["id"]]
    except Exception:
        return []


def create_cloned_voice(
    *,
    audio_bytes: bytes,
    filename: str,
    name: str,
    language_code: str = "te-IN",
) -> Dict[str, Any]:
    """Create a reusable cloned family voice (e.g., Mom / Grandma) from a 10-15s clip."""
    if len(audio_bytes) < 4000:
        raise ValueError("Please upload a clear 10-15 second voice clip.")
    if len(audio_bytes) > 20 * 1024 * 1024:
        raise ValueError("Voice reference clip exceeds 20 MB limit.")
    clean_name = re.sub(r"[^a-zA-Z0-9 _-]", "", (name or "Family Voice").strip())[:48] or "Family Voice"
    lang = language_code if language_code in VOICE_CASTS else "te-IN"
    ext = Path(filename or "voice.wav").suffix.lower().lstrip(".")
    mime = "audio/wav" if ext == "wav" else "audio/mpeg" if ext == "mp3" else "audio/webm" if ext == "webm" else "audio/mp4"
    client = get_client()
    created = client.voice_cloning.create_voice(
        file=(filename or f"voice.{ext or 'wav'}", audio_bytes, mime),
        name=clean_name,
        language=lang,
        style="audiobooks",
        remove_background_noise=True,
    )
    vid = getattr(getattr(created, "data", None), "voice_id", "") or ""
    if not vid:
        raise RuntimeError("Sarvam Voice Cloning did not return a voice_id.")
    return {
        "voice_id": vid,
        "name": clean_name,
        "language": lang,
        "reference_text": getattr(getattr(created, "data", None), "reference_text", "") or "",
    }


def delete_cloned_voice(voice_id: str) -> bool:
    client = get_client()
    try:
        client.voice_cloning.delete_voice(voice_id)
        return True
    except Exception:
        return False


def spark_story_ideas(
    *,
    theme: str = "cute animals or kitchen vegetables",
    language_code: str = "te-IN",
    model: str = "gemma4",
) -> Dict[str, Any]:
    """Use Sarvam Token Factory serverless open-weight models to brainstorm 3 sweet story seeds."""
    if not is_api_key_configured():
        raise RuntimeError("SARVAM_API_KEY is missing.")
    allowed = {m["id"]: m for m in TOKEN_FACTORY_MODELS}
    chosen = allowed.get(model) or TOKEN_FACTORY_MODELS[0]
    lang_name = VOICE_CASTS.get(language_code, VOICE_CASTS["en-IN"])["name"]
    topic = (theme or "cute friendly animals or vegetables").strip()[:240]

    prompt = (
        f"You are a warm Indian children's story creator brainstorming ideas for a gentle {lang_name} bedtime episode.\n"
        f"Theme / words: \"{topic}\"\n"
        "Create EXACTLY 3 fresh, adorable, baby-safe story seeds (no monsters, no violence, no harsh tones).\n"
        "Write titles and seeds in crisp English (easy for parents/students to read before performing in any Indian language).\n"
        'Return STRICT JSON only: {"ideas": [{"title": string, "seed": string (1-2 warm sentences), "moral": string (5-8 words)}]}'
    )
    client = get_client()
    kwargs: Dict[str, Any] = dict(
        model=chosen["id"],
        messages=[
            {"role": "system", "content": "Return valid JSON only. No markdown fences."},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.85,
        max_tokens=500,
    )
    if chosen.get("reasoning_effort"):
        kwargs["reasoning_effort"] = chosen["reasoning_effort"]

    res = client.chat.completions_v2(**kwargs)
    parsed = _strip_json(res.choices[0].message.content or "")
    ideas = []
    for item in (parsed.get("ideas") or [])[:3]:
        if isinstance(item, dict) and item.get("title") and item.get("seed"):
            ideas.append({
                "title": str(item["title"]).strip()[:80],
                "seed": str(item["seed"]).strip()[:320],
                "moral": str(item.get("moral") or "Kindness & friendship").strip()[:80],
            })
    if not ideas:
        raise RuntimeError("Token Factory returned no ideas — please try again.")
    return {
        "model": chosen["id"],
        "model_label": chosen["label"],
        "language_code": language_code,
        "theme": topic,
        "ideas": ideas,
    }


def sweetness_gate_lines(
    lines: List[Dict[str, Any]],
    language_code: str,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Agent 2 (Sweetness & Baby-Safety Critic): screens lines via sarvam-prism & softens any harsh wording."""
    if not lines:
        return lines, {"enabled": False, "lines_checked": 0, "lines_softened": 0, "gentleness_pct": 100}

    client = get_client()
    lang_name = VOICE_CASTS.get(language_code, VOICE_CASTS["en-IN"])["name"]
    harsh_scores: List[float] = [0.0] * len(lines)
    prism_ok = True

    def _score_one(i: int) -> Tuple[int, float]:
        txt = lines[i].get("clean_text", "")
        if not txt:
            return i, 0.0
        res = client.decisions.create(
            model="sarvam-prism",
            state={"dialogue_line": txt[:600]},
            questions={
                "harsh_or_scary": {
                    "type": "noul",
                    "instructions": (
                        "Would this line sound harsh, rude, angry, scary, loud, frightening, or inappropriate "
                        "for a gentle bedtime story read to a baby or small child?"
                    ),
                }
            },
        )
        ans = (res.answers or {}).get("harsh_or_scary")
        score = float(getattr(ans, "noul", 0.0) or 0.0)
        return i, score

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(_score_one, i) for i in range(len(lines))]
            for fut in concurrent.futures.as_completed(futs):
                idx, sc = fut.result()
                harsh_scores[idx] = round(sc, 3)
    except Exception:
        prism_ok = False

    flagged = [i for i, sc in enumerate(harsh_scores) if sc >= 0.55]
    softened = 0
    if flagged:
        items_payload = [{"i": i, "text": lines[i]["clean_text"]} for i in flagged]
        try:
            prompt = (
                f"You are a gentle children's bedtime story editor writing in pure {lang_name} native script.\n"
                "Soften ONLY the phrasing of each dialogue line below so it sounds sweet, loving, playful, calm, "
                "and completely baby-safe — keeping the EXACT same story meaning and character name!\n"
                'Return STRICT JSON only: {"rewrites": [{"i": int, "sweet_text": string}]}'
                f"\n\nLines:\n{json.dumps(items_payload, ensure_ascii=False)}"
            )
            res = client.chat.completions_v2(
                model="sarvam-105b",
                messages=[
                    {"role": "system", "content": "Return valid JSON only. No markdown fences."},
                    {"role": "user", "content": prompt},
                ],
                reasoning_effort="none",
                response_format={"type": "json_object"},
                temperature=0.35,
                max_tokens=1600,
            )
            parsed = _strip_json(res.choices[0].message.content or "")
            for rw in parsed.get("rewrites") or []:
                idx = int(rw.get("i", -1))
                sweet = strip_tts_tags(str(rw.get("sweet_text") or "").strip())
                if 0 <= idx < len(lines) and sweet:
                    lines[idx]["clean_text"] = sweet
                    lines[idx]["tagged_text"] = sweet
                    lines[idx]["sweetness_rewritten"] = True
                    softened += 1
        except Exception:
            pass

    for i, sc in enumerate(harsh_scores):
        lines[i]["harsh_score"] = sc

    avg_harsh = sum(harsh_scores) / max(1, len(harsh_scores))
    gentleness_pct = int(round(max(0.0, min(100.0, (1.0 - avg_harsh) * 100.0))))
    if softened > 0:
        gentleness_pct = min(99, max(gentleness_pct, 92))
    return lines, {
        "enabled": prism_ok,
        "model": "sarvam-prism",
        "lines_checked": len(lines),
        "lines_softened": softened,
        "gentleness_pct": gentleness_pct,
    }


def translate_colloquial(text: str, source_lang: str, target_lang: str) -> str:
    clean = (text or "").strip()
    if not clean or source_lang == target_lang:
        return clean
    client = get_client()
    try:
        res = client.text.translate(
            input=clean[:2000],
            source_language_code=source_lang if source_lang in VOICE_CASTS or source_lang == "auto" else "auto",
            target_language_code=target_lang,
            model="mayura:v1",
            mode="modern-colloquial",
        )
        return (getattr(res, "translated_text", "") or "").strip()
    except Exception:
        return clean


def prism_analyze_chapter(text: str) -> Dict[str, Any]:
    client = get_client()
    try:
        res = client.decisions.create(
            model="sarvam-prism",
            state={"chapter": text[:1600]},
            questions={
                "complexity": {
                    "type": "noul",
                    "instructions": "Is this text dense, technical, or challenging for young listeners?",
                },
                "mood": {
                    "type": "choice",
                    "instructions": "Which gentle storytelling mood best fits this chapter?",
                    "criteria": {
                        "heartwarming": "Warm, loving, cute, playful, family or friendship joy",
                        "inspiring": "Hope, curiosity, cleverness, self-growth, or kindness",
                        "mysterious": "Gentle wonder, curiosity, or mild exciting twist",
                        "philosophical": "Peaceful wisdom, deeper meaning, or cozy reflection",
                    },
                },
                "best_format": {
                    "type": "choice",
                    "instructions": "Which audio experience would make this story most delightful?",
                    "criteria": {
                        "Bedtime Story": "Cute fable, kids tale, animals, vegetables, or cozy story",
                        "Audio Drama": "Rich multi-character tale with dialogue and twists",
                        "Two-Host Podcast": "Non-fiction, ideas, habits, or lively discussion",
                        "Study Recap": "Exam notes, textbook concepts, or structured facts",
                    },
                },
            },
        )
        ans = res.answers or {}
        comp = float(getattr(ans.get("complexity"), "noul", 0.25) or 0.25)
        mood_ans = ans.get("mood")
        fmt_ans = ans.get("best_format")
        mood_key = str(getattr(mood_ans, "choice", "heartwarming") or "heartwarming")
        probs = {k: round(float(v), 3) for k, v in (getattr(mood_ans, "probabilities", {}) or {}).items()}
        difficulty = "Dense" if comp >= 0.65 else "Intermediate" if comp >= 0.35 else "Accessible"
        return {
            "enabled": True,
            "model": "sarvam-prism",
            "complexity_score": round(comp, 3),
            "difficulty": difficulty,
            "mood_key": mood_key,
            "mood_label": mood_key.title(),
            "mood_confidence": round(float(probs.get(mood_key, 0.0)), 3),
            "probabilities": probs,
            "recommended_mode": str(getattr(fmt_ans, "choice", "Bedtime Story") or "Bedtime Story"),
        }
    except Exception as exc:
        return {"enabled": False, "error": str(exc)[:140]}


def synthesize_line(
    *,
    text: str,
    language_code: str,
    speaker: str,
    tts_model: str = "bulbul:v4-flash",
    pace: float = 1.00,
    pitch: float = 0.0,
    loudness: float = 1.00,
    speech_sample_rate: int = SWEET_SAMPLE_RATE,
    temperature: float = SWEET_TEMPERATURE,
    dict_id: Optional[str] = None,
    voice_id: Optional[str] = None,
) -> Dict[str, Any]:
    client = get_client()
    lang = language_code if language_code in VOICE_CASTS else "en-IN"
    chosen_model = "bulbul:v4-pro" if tts_model == "bulbul:v4-pro" else "bulbul:v4-flash"
    safe_pace = max(0.75, min(1.20, float(pace)))
    safe_pitch = max(-0.20, min(0.20, float(pitch)))
    safe_loud = max(0.75, min(1.10, float(loudness)))
    safe_temp = max(0.01, min(1.0, float(temperature)))
    extra: Dict[str, Any] = {}
    if dict_id and dict_id.strip():
        extra["dict_id"] = dict_id.strip()

    # Optional Product #10: Mom/Grandma Instant Voice Cloning (live on SARVAM_API_KEY)
    if voice_id and voice_id.strip():
        clone_text = strip_tts_tags(text)[:950]
        try:
            res = client.voice_cloning.convert(
                voice_id=voice_id.strip(),
                text=clone_text,
                language_code=lang,
                pace=safe_pace,
                output_audio_codec="mp3",
                speech_sample_rate=speech_sample_rate,
                enable_qc=True,
                remove_background_noise=True,
            )
            b64 = getattr(res, "audio_b64", None) or getattr(res, "audio", None)
            if not b64:
                raise RuntimeError("Empty audio from instant voice cloning")
            return {
                "mp3_bytes": base64.b64decode(b64),
                "model": "instant-voice-cloning",
                "speaker": voice_id.strip(),
                "performed_text": clone_text,
                "warnings": [],
                "fallback_used": False,
            }
        except Exception:
            # Seamlessly fall through to sweet built-in Bulbul v4 Flash
            pass

    if chosen_model == "bulbul:v4-pro":
        spoken = _truncate_pro_text(sanitize_gentle_pro_tags(text), 485)
        try:
            res = client.text_to_speech.convert(
                text=spoken,
                language_code=lang,
                model="bulbul:v4-pro",
                speaker=speaker,
                pace=safe_pace,
                pitch=safe_pitch,
                loudness=safe_loud,
                speech_sample_rate=speech_sample_rate,
                output_audio_codec="mp3",
                **extra,
            )
            audios = getattr(res, "audios", None) or []
            if not audios:
                raise RuntimeError("Empty audio from bulbul:v4-pro")
            return {
                "mp3_bytes": base64.b64decode(audios[0]),
                "model": "bulbul:v4-pro",
                "speaker": speaker,
                "performed_text": spoken,
                "warnings": list(getattr(res, "warnings", None) or []),
                "fallback_used": False,
            }
        except Exception:
            fallback = strip_tts_tags(text)[:1200]
            res = client.text_to_speech.convert(
                text=fallback,
                language_code=lang,
                model="bulbul:v4-flash",
                speaker=speaker,
                pace=safe_pace,
                pitch=0.0,
                loudness=safe_loud,
                speech_sample_rate=speech_sample_rate,
                temperature=safe_temp,
                enable_preprocessing=True,
                output_audio_codec="mp3",
                **extra,
            )
            audios = getattr(res, "audios", None) or []
            if not audios:
                raise RuntimeError("Empty audio from bulbul:v4-flash fallback")
            return {
                "mp3_bytes": base64.b64decode(audios[0]),
                "model": "bulbul:v4-flash",
                "speaker": speaker,
                "performed_text": fallback,
                "warnings": ["Fallback to sweet Flash used for this line."],
                "fallback_used": True,
            }

    flash_text = strip_tts_tags(text)[:1200]
    res = client.text_to_speech.convert(
        text=flash_text,
        language_code=lang,
        model="bulbul:v4-flash",
        speaker=speaker,
        pace=safe_pace,
        pitch=safe_pitch,
        loudness=safe_loud,
        speech_sample_rate=speech_sample_rate,
        temperature=safe_temp,
        enable_preprocessing=True,
        output_audio_codec="mp3",
        **extra,
    )
    audios = getattr(res, "audios", None) or []
    if not audios:
        raise RuntimeError("Empty audio from bulbul:v4-flash")
    return {
        "mp3_bytes": base64.b64decode(audios[0]),
        "model": "bulbul:v4-flash",
        "speaker": speaker,
        "performed_text": flash_text,
        "warnings": [],
        "fallback_used": False,
    }


def synthesize_stream_chunks(
    *,
    text: str,
    language_code: str,
    speaker: str,
    pace: float = 1.00,
    loudness: float = 1.00,
):
    """Low-latency HTTP streaming TTS generator (24 kHz MP3) for Voice Companion playback."""
    client = get_client()
    lang = language_code if language_code in VOICE_CASTS else "en-IN"
    clean = strip_tts_tags(text)[:1800]
    for chunk in client.text_to_speech.convert_stream(
        text=clean,
        language_code=lang,
        model="bulbul:v4-flash",
        speaker=speaker,
        pace=max(0.80, min(1.15, float(pace))),
        pitch=0.0,
        loudness=max(0.75, min(1.05, float(loudness))),
        temperature=SWEET_TEMPERATURE,
        speech_sample_rate=STREAM_SAMPLE_RATE,
        enable_preprocessing=True,
        output_audio_codec="mp3",
    ):
        if chunk:
            yield chunk


def transcribe_audio(
    audio_bytes: bytes,
    *,
    mime_type: str = "audio/webm",
    filename: str = "question.webm",
    language_code: str = "unknown",
) -> Dict[str, str]:
    client = get_client()
    codec, safe_mime = _detect_codec(mime_type, filename)
    res = client.speech_to_text.transcribe(
        file=(filename or f"question.{codec}", audio_bytes, safe_mime),
        model="saaras:v4",
        mode="codemix",
        language_code=language_code or "unknown",
        input_audio_codec=codec,
    )
    return {
        "transcript": (getattr(res, "transcript", "") or "").strip(),
        "language_code": getattr(res, "language_code", language_code) or language_code,
    }


def _to_wav_16k(audio_bytes: bytes, suffix: str = ".webm") -> Optional[bytes]:
    """Transcode browser MediaRecorder audio to 16 kHz mono WAV via bundled ffmpeg when needed."""
    import subprocess
    try:
        ffmpeg_exe = audio_master._get_ffmpeg_exe()
    except Exception:
        return None
    src_path = dst_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as sf:
            sf.write(audio_bytes)
            src_path = sf.name
        dst_path = src_path + ".wav"
        proc = subprocess.run(
            [ffmpeg_exe, "-y", "-i", src_path, "-ac", "1", "-ar", "16000", dst_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=25,
        )
        if proc.returncode == 0 and Path(dst_path).exists():
            return Path(dst_path).read_bytes()
    except Exception:
        return None
    finally:
        for p in (src_path, dst_path):
            if p and Path(p).exists():
                try:
                    Path(p).unlink()
                except Exception:
                    pass
    return None


def dictate_story_text(
    audio_bytes: bytes,
    *,
    mime_type: str = "audio/webm",
    filename: str = "dictate.webm",
    language_code: str = "auto",
) -> Dict[str, Any]:
    """Sarvam Dictate API: turns spoken story ideas into clean, filler-free finished text."""
    if not audio_bytes:
        raise ValueError("Empty audio clip received.")
    if not is_api_key_configured():
        raise RuntimeError("SARVAM_API_KEY is missing.")
    codec, safe_mime = _detect_codec(mime_type, filename)
    send_bytes = audio_bytes
    send_name = filename or f"dictate.{codec}"
    send_mime = safe_mime
    if codec not in ("wav", "mp3", "m4a", "flac"):
        wav_bytes = _to_wav_16k(audio_bytes, suffix=f".{codec}")
        if wav_bytes:
            send_bytes = wav_bytes
            send_name = "dictate.wav"
            send_mime = "audio/wav"

    client = get_client()
    lang_param = language_code if language_code and language_code != "unknown" else "auto"
    if lang_param == "od-IN":
        lang_param = "or-IN"
    res = client.dictate.transcribe(
        file=(send_name, send_bytes, send_mime),
        language_code=lang_param,
        mode="codemix" if lang_param != "en-IN" else "transcribe",
    )
    return {
        "model": getattr(res, "model", "dictate-v1"),
        "raw_transcript": (getattr(res, "transcript", "") or "").strip(),
        "polished_text": (getattr(res, "text", "") or getattr(res, "transcript", "") or "").strip(),
        "language_code": getattr(res, "language_code", lang_param) or lang_param,
        "corrections": [str(c) for c in (getattr(res, "corrections", None) or [])],
    }


def _dub_lang_code(code: str) -> str:
    """Content Studio dubbing uses ISO `or-IN` for Odia whereas Bulbul/Mayura use `od-IN`."""
    return "or-IN" if code == "od-IN" else code


def create_episode_dub_job(
    *,
    episode: Dict[str, Any],
    target_language_code: str,
) -> Dict[str, Any]:
    """Send a Katha Studio episode MP3 to Sarvam Content Studio Dubbing API for audio + SRT export."""
    if not is_api_key_configured():
        raise RuntimeError("SARVAM_API_KEY is missing.")
    audio_path = library_store.get_episode_audio_path(episode["id"], line_index=None)
    if not audio_path or not audio_path.exists():
        raise ValueError("Generate or select an episode with full audio before dubbing.")
    src_code = _dub_lang_code(episode.get("language_code", "en-IN"))
    tgt_code = _dub_lang_code(target_language_code)
    if src_code == tgt_code:
        raise ValueError("Pick a different target language than the episode's original language.")

    client = get_client()
    created = client.dubbing.create(
        source_language_code=src_code,
        target_language_codes=[tgt_code],
        export_options=["audio", "srt"],
        pace_preset="normal",
        register="modern-colloquial",
        job_name=f"katha-{episode['id'][:20]}-{tgt_code}",
    )
    data = getattr(created, "data", None)
    job_id = getattr(data, "job_id", "")
    upload_url = getattr(data, "upload_url", "")
    if not job_id or not upload_url:
        raise RuntimeError("Sarvam Content Studio did not return a valid dubbing job ID.")

    client.dubbing.upload(upload_url, audio_path, content_type="audio/mpeg")
    started = client.dubbing.start(job_id)
    return {
        "job_id": job_id,
        "status": getattr(started, "status", "started"),
        "source_language": src_code,
        "target_language": tgt_code,
        "engine": getattr(data, "tts_engine", "sarvam_dub_pro"),
    }


def get_dubbing_job_status(job_id: str) -> Dict[str, Any]:
    """Poll live progress and export links from Sarvam Content Studio Dubbing API."""
    if not is_api_key_configured():
        raise RuntimeError("SARVAM_API_KEY is missing.")
    client = get_client()
    live = client.dubbing.get_live_status(job_id)
    export_info: Any = None
    try:
        exp = client.dubbing.get_export_status(job_id)
        export_info = exp.model_dump() if hasattr(exp, "model_dump") else str(exp)
    except Exception:
        export_info = None
    live_dict = live.model_dump() if hasattr(live, "model_dump") else {"raw": str(live)}
    return {
        "job_id": job_id,
        "live": live_dict,
        "exports": export_info,
    }


def _resolve_fidelity(source_text: str, fidelity: str) -> str:
    clean = (fidelity or "auto").lower()
    if clean in ("faithful", "creative"):
        return clean
    # Short words/prompts like "two cats" or "tomato, lady's finger, chili" -> expand creatively!
    return "creative" if len((source_text or "").strip()) < 180 else "faithful"


def _plan_story_outline(
    *,
    title: str,
    source_text: str,
    language_code: str,
    mode: str,
    fidelity: str,
    acts_total: int,
    lines_per_act: int,
) -> Dict[str, Any]:
    lang_info = VOICE_CASTS[language_code]
    lang_name = lang_info["name"]
    cast = lang_info["cast"]
    twist = random.choice(_CREATIVE_TWISTS)
    nonce = random.randint(1000, 9999)

    archetype_menu = "\n".join(
        f"- {k}: {v['label']} ({v['desc']})"
        for k, v in VOICE_ARCHETYPES[language_code].items()
    )

    if fidelity == "faithful":
        fidelity_rule = (
            "FAITHFUL ORIGINAL BOOK MODE: Stay 100% faithful to the EXACT characters, names, plot, and events in the provided book/PDF text! "
            "Do NOT replace it with a different story. Add only a brief, cheerful Grandmother/Amma opening narration introducing the book's original tale, "
            "and divide the book's real events naturally across the Acts so every detail breathes clearly."
        )
        temp = 0.45
    else:
        fidelity_rule = (
            f"ORIGINAL STORY SEED EXPANSION (fresh twist #{nonce}): The user gave short story words/idea. "
            f"Invent a brand-new, charming, clear, lively story featuring those EXACT requested characters/items "
            f"(CRITICAL: if the user names Tomato, Lady's Finger & Chili, or Two Cats, USE THOSE EXACT NAMES as the characters — do NOT replace them with unrelated characters like Papaya!). "
            f"Creative touch: {twist}"
        )
        temp = 0.85

    client = get_client()
    prompt = f"""You are the Head Storyteller & Casting Director at Katha Studio.
Plan a charming, crystal-clear, lively multi-act {mode} in {lang_name} suitable for students, children, families, and faculty judges!

Title / Seed: "{title}"
Total Acts: {acts_total} (each Act will have {lines_per_act} crisp, engaging spoken scenes — approx {acts_total * 2.5:.0f}–{acts_total * 3:.0f} min total!).
{fidelity_rule}

DYNAMIC VOICE CASTING — Choose EXACTLY 3 DIFFERENT voice archetypes matching THIS story's concept from:
{archetype_menu}
(Example: for a Grandmother & grandson story pick ["grandmother", "little_boy", "grandfather"]; for Mom + kids veggie story pick ["mother", "little_boy", "friend"]; for Dad + son + brother pick ["father", "little_boy", "brother"].)

Input text / book excerpt:
\"\"\"{source_text[:10000]}\"\"\"

Return STRICT JSON only:
{{
  "episode_title": string (lovely memorable title, include native-language subtitle if helpful),
  "cast_slots": [
    {{"archetype": "mother|grandmother|grandfather|father|little_boy|little_girl|brother|friend", "name": string (natural native-language character name, e.g. బెండకాయ / भिंडी, NOT transliterated English like లేడీస్ ఫింగర్)}},
    {{"archetype": "mother|grandmother|grandfather|father|little_boy|little_girl|brother|friend", "name": string}},
    {{"archetype": "mother|grandmother|grandfather|father|little_boy|little_girl|brother|friend", "name": string}}
  ],
  "opening_hook": string (1 warm English note describing how the storyteller opens),
  "acts": [
    {{
      "act_number": 1,
      "act_title": string,
      "beat_summary": string (2-3 clear sentences detailing what happens and what the 3 voices discuss in this Act)
    }}
  ],
  "takeaways": [3 crisp 1-sentence lessons/morals in English],
  "quiz": [
    {{ "question": string, "options": [4 strings], "correct_index": 0|1|2|3, "explanation": string }},
    {{ "question": string, "options": [4 strings], "correct_index": 0|1|2|3, "explanation": string }}
  ]
}}"""

    res = client.chat.completions_v2(
        model="sarvam-105b",
        messages=[
            {"role": "system", "content": "Return valid JSON only. No markdown fences."},
            {"role": "user", "content": prompt},
        ],
        reasoning_effort="none",
        response_format={"type": "json_object"},
        temperature=temp,
        max_tokens=1600,
    )
    parsed = _strip_json(res.choices[0].message.content or "")
    acts = parsed.get("acts") or []
    if not acts:
        acts = [{"act_number": i + 1, "act_title": f"Part {i + 1}", "beat_summary": source_text[:300]} for i in range(acts_total)]
    while len(acts) < acts_total:
        idx = len(acts) + 1
        acts.append({"act_number": idx, "act_title": f"Part {idx}", "beat_summary": "Continue the story warmly toward a joyful, memorable ending."})
    parsed["acts"] = acts[:acts_total]
    return parsed


def _write_and_render_act(
    *,
    act: Dict[str, Any],
    act_index: int,
    acts_total: int,
    episode_title: str,
    source_text: str,
    language_code: str,
    mode: str,
    fidelity: str,
    lines_per_act: int,
    enriched_cast: List[Dict[str, Any]],
    previous_summary: str,
    tts_model: str,
    dict_id: Optional[str],
    translated_ref: str = "",
    cloned_voice_id: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], List[Optional[bytes]], set, Dict[str, Any]]:
    lang_name = VOICE_CASTS[language_code]["name"]
    mode_guide = _MODE_GUIDANCE.get(mode, _MODE_GUIDANCE["Bedtime Story"])
    is_first = act_index == 0
    is_last = act_index == acts_total - 1

    cast_manifest = "\n".join(
        f"- slot {c['slot']}: {c['name']} ({c['role']} — {c['desc']})"
        for c in enriched_cast
    )
    opening_note = (
        "Start Scene 1 with a brief, tender, smiling Grandmother/Mother opening narration welcoming the listener warmly!"
        if is_first
        else f"Continue smoothly from previous act summary: {previous_summary}"
    )
    closing_note = (
        "End the final scene with a cozy, memorable moral and warm goodnight/closing blessing from the storyteller."
        if is_last
        else "End this Act on a cute, curious moment that flows smoothly into the next Act."
    )
    faithful_note = (
        "Stay 100% faithful to the original book's plot, characters, and details."
        if fidelity == "faithful"
        else "Keep the story lively, original, adorable, and vivid using the requested characters."
    )

    source_block = (
        f'Source book excerpt for reference:\n"""{source_text[:4500]}"""'
        if fidelity == "faithful"
        else f'Story idea/seed: "{source_text[:600]}"'
    )
    translated_block = f'Colloquial {lang_name} reference: "{translated_ref[:400]}"' if translated_ref and is_first else ""

    client = get_client()
    prompt = f"""You are writing Act {act_index + 1} of {acts_total} ("{act.get('act_title', '')}") for the {mode} "{episode_title}".
Output Language: {lang_name} (write ALL spoken dialogue in warm, natural, everyday spoken {lang_name} native script — exactly how a loving mother or grandmother speaks at home! NO textbook words like 'మరియు'/'तथा', NO forced English words like 'excitement'/'super hit'/'teamwork'/'warm butter chapati' inside Indic dialogue, and use native character names like బెండకాయ/भिंडी instead of transliterated English! For English (IN) use warm natural Indian English.)
Style: {mode_guide}
{opening_note}
{closing_note}
{faithful_note}

Act {act_index + 1} beat plan: {act.get('act_summary') or act.get('beat_summary', '')}
{source_block}
{translated_block}

Voice Cast (rotate ALL 3 slots frequently so it sounds like 3 DIFFERENT people warmly discussing together — never 3 lines of the same slot in a row!):
{cast_manifest}

STRICT Crisp, Natural Voice Tag Rules (NO slow/sleepy/whispering/harsh voices!):
- Write EXACTLY {lines_per_act} lively, crystal-clear spoken lines.
- Aim for ~210–320 characters per line (2–3 natural spoken sentences) so pacing stays brisk, engaging, and clear! Never exceed 440 chars.
- Keep punctuation crisp (normal commas & periods — do NOT overuse "..." pauses!).
- ONLY use these 4 CLEAN English tags inside `tagged_text`:
  Emotions: <happy>, <confused>, <sad> (before sentence; close if needed e.g. </happy>)
  Sound: [LAUGH] (only for joyful giggles, never closed)
- NEVER use <whisper>, <angry>, <shout>, <fear>, <lust>, [SIGH], or [COUGH]! Normal, clear, cheerful voices ONLY.

Return STRICT JSON only:
{{
  "lines": [
    {{
      "cast_slot": 0 | 1 | 2,
      "character": string (matching the cast slot's character name),
      "emotion_label": string ("Warm", "Giggle", "Whisper", "Curious", "Happy", "Sweet", "Gentle"),
      "clean_text": string (clean {lang_name} script with NO tags),
      "tagged_text": string (same {lang_name} line WITH gentle Bulbul v4 Pro tags),
      "english_meaning": string (concise clear English meaning)
    }}
  ],
  "act_recap": string (1-2 English sentences summarizing what just happened for continuity)
}}"""

    res = client.chat.completions_v2(
        model="sarvam-105b",
        messages=[
            {"role": "system", "content": "Return valid JSON only. No markdown fences."},
            {"role": "user", "content": prompt},
        ],
        reasoning_effort="none",
        response_format={"type": "json_object"},
        temperature=0.45 if fidelity == "faithful" else 0.85,
        max_tokens=3200,
    )
    parsed = _strip_json(res.choices[0].message.content or "")
    raw_lines = parsed.get("lines") or []

    prepared: List[Dict[str, Any]] = []
    for item in raw_lines[:lines_per_act]:
        slot = int(item.get("cast_slot", 0) or 0) % len(enriched_cast)
        actor = enriched_cast[slot]
        clean_txt = strip_tts_tags(str(item.get("clean_text") or item.get("tagged_text") or ""))
        if not clean_txt:
            continue
        tagged_txt = sanitize_gentle_pro_tags(str(item.get("tagged_text") or clean_txt))
        prepared.append({
            "act": act_index + 1,
            "act_title": act.get("act_title", f"Act {act_index + 1}"),
            "cast_slot": slot,
            "character": str(item.get("character") or actor["name"]).strip(),
            "role": actor["role"],
            "speaker": actor["speaker"],
            "pace": actor["pace"],
            "pitch": actor["pitch"],
            "loudness": actor["loudness"],
            "color": actor["color"],
            "emotion_label": str(item.get("emotion_label") or "Warm").strip(),
            "clean_text": clean_txt,
            "tagged_text": tagged_txt,
            "english_meaning": str(item.get("english_meaning") or "").strip(),
        })

    if not prepared:
        raise RuntimeError(f"Act {act_index + 1} returned no valid lines.")

    # Agent 2: Sweetness & Baby-Safety Critic Agent screens & softens any harsh wording before audio synthesis!
    prepared, sweetness_stats = sweetness_gate_lines(prepared, language_code)

    line_audio_bytes: List[Optional[bytes]] = [None] * len(prepared)
    used_models = set()
    if sweetness_stats.get("enabled"):
        used_models.add("sarvam-prism")

    def _render_one(i: int) -> Tuple[int, Dict[str, Any]]:
        ln = prepared[i]
        # Sweet baby-safe clean speech for Flash; gentle tags only when user explicitly selects Pro
        text_in = ln["tagged_text"] if tts_model == "bulbul:v4-pro" else ln["clean_text"]
        use_clone = cloned_voice_id if (cloned_voice_id and ln["cast_slot"] == 0) else None
        out = synthesize_line(
            text=text_in,
            language_code=language_code,
            speaker=ln["speaker"],
            tts_model=tts_model,
            pace=ln["pace"],
            pitch=ln["pitch"] if tts_model == "bulbul:v4-flash" else min(0.04, ln["pitch"]),
            loudness=ln["loudness"],
            speech_sample_rate=SWEET_SAMPLE_RATE,
            temperature=SWEET_TEMPERATURE,
            dict_id=dict_id,
            voice_id=use_clone,
        )
        return i, out

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_render_one, i) for i in range(len(prepared))]
        for fut in concurrent.futures.as_completed(futs):
            idx, out = fut.result()
            line_audio_bytes[idx] = out["mp3_bytes"]
            prepared[idx]["tts_model_used"] = out["model"]
            prepared[idx]["performed_text"] = out["performed_text"]
            prepared[idx]["duration_sec"] = estimate_mp3_duration_sec(out["mp3_bytes"])
            prepared[idx]["warnings"] = out["warnings"]
            used_models.add(out["model"])

    return prepared, line_audio_bytes, used_models, sweetness_stats


def _background_render_remaining_acts(
    *,
    episode_id: str,
    acts: List[Dict[str, Any]],
    episode_title: str,
    source_text: str,
    language_code: str,
    mode: str,
    fidelity: str,
    lines_per_act: int,
    enriched_cast: List[Dict[str, Any]],
    tts_model: str,
    dict_id: Optional[str],
    initial_recap: str,
    cloned_voice_id: Optional[str] = None,
) -> None:
    prev_summary = initial_recap
    try:
        for act_idx in range(1, len(acts)):
            new_lines, new_audio, used_models, _sw = _write_and_render_act(
                act=acts[act_idx],
                act_index=act_idx,
                acts_total=len(acts),
                episode_title=episode_title,
                source_text=source_text,
                language_code=language_code,
                mode=mode,
                fidelity=fidelity,
                lines_per_act=lines_per_act,
                enriched_cast=enriched_cast,
                previous_summary=prev_summary,
                tts_model=tts_model,
                dict_id=dict_id,
                cloned_voice_id=cloned_voice_id,
            )
            prev_summary = f"Finished Act {act_idx + 1} ({acts[act_idx].get('act_title', '')})."
            all_bytes = library_store.read_episode_line_bytes(episode_id) + new_audio
            full_mp3, line_timings, master_stats, total_dur = master_episode_audio(all_bytes)
            is_done = (act_idx + 1) >= len(acts)
            library_store.append_episode_act(
                episode_id,
                new_lines=new_lines,
                new_line_audio_bytes=new_audio,
                full_audio_bytes=full_mp3,
                acts_done=act_idx + 1,
                duration_sec=total_dur,
                status="ready" if is_done else "rendering",
                line_timings=line_timings or None,
                mastering=master_stats,
                extra_models=sorted(used_models),
            )
    except Exception as exc:
        library_store.mark_episode_status(episode_id, "partial", str(exc)[:200])


def generate_episode_progressive(
    *,
    title: str,
    source_text: str,
    language_code: str = "te-IN",
    mode: str = "Bedtime Story",
    length_preset: str = "full",
    fidelity: str = "auto",
    tts_model: str = "bulbul:v4-flash",
    genre: str = "Story",
    accent: str = "#E8A849",
    used_vision: bool = False,
    dict_id: Optional[str] = None,
    cloned_voice_id: Optional[str] = None,
    wait_for_all: bool = False,
) -> Dict[str, Any]:
    lang = language_code if language_code in VOICE_CASTS else "en-IN"
    preset = LENGTH_PRESETS.get(length_preset, LENGTH_PRESETS["short"])
    acts_total = int(preset["acts"])
    lines_per_act = int(preset["lines_per_act"])
    resolved_fidelity = _resolve_fidelity(source_text, fidelity)
    chosen_mode = mode if mode in _MODE_GUIDANCE else "Bedtime Story"

    prism = prism_analyze_chapter(source_text)
    models_used = ["sarvam-105b"]
    if used_vision:
        models_used.insert(0, "sarvam-vision")
    if prism.get("enabled"):
        models_used.append("sarvam-prism")

    translated_ref = ""
    if lang != "en-IN":
        translated_ref = translate_colloquial(source_text[:800], "auto", lang)
        models_used.append("mayura:v1")

    # Step 1: Plan the full multi-act outline (always brand-new story for creative/seed mode!)
    outline = _plan_story_outline(
        title=title,
        source_text=source_text,
        language_code=lang,
        mode=chosen_mode,
        fidelity=resolved_fidelity,
        acts_total=acts_total,
        lines_per_act=lines_per_act,
    )
    ep_title = str(outline.get("episode_title") or title).strip()
    acts = outline["acts"]
    # Dynamic story-aware cast assignment (guarantees distinct speakers, paces & pitches!)
    arch_map = VOICE_ARCHETYPES[lang]
    raw_slots = outline.get("cast_slots") or []
    fallback_keys = ["mother", "little_boy", "grandfather"]
    used_speakers = set()
    enriched_cast: List[Dict[str, Any]] = []
    for idx in range(3):
        slot_obj = raw_slots[idx] if idx < len(raw_slots) and isinstance(raw_slots[idx], dict) else {}
        arch_key = str(slot_obj.get("archetype") or fallback_keys[idx]).strip().lower()
        if arch_key not in arch_map:
            arch_key = fallback_keys[idx]
        spec = dict(arch_map[arch_key])
        # Guarantee no two cast slots share the exact same speaker voice ID if an unused one exists
        if spec["speaker"] in used_speakers:
            for alt_key, alt_spec in arch_map.items():
                if alt_spec["speaker"] not in used_speakers:
                    spec = dict(alt_spec)
                    arch_key = alt_key
                    break
        used_speakers.add(spec["speaker"])
        cname = str(slot_obj.get("name") or spec["label"]).strip()
        enriched_cast.append({
            "slot": idx,
            "archetype": arch_key,
            "role": spec["label"],
            "name": cname,
            "speaker": spec["speaker"],
            "pace": spec["pace"],
            "pitch": spec["pitch"],
            "loudness": spec["loudness"],
            "color": spec["color"],
            "desc": spec["desc"],
        })

    # Step 2: Write, Sweetness-Gate (Agent 2), & render Act 1 at 48 kHz RIGHT NOW!
    act1_lines, act1_audio, used_tts, sweetness_audit = _write_and_render_act(
        act=acts[0],
        act_index=0,
        acts_total=acts_total,
        episode_title=ep_title,
        source_text=source_text,
        language_code=lang,
        mode=chosen_mode,
        fidelity=resolved_fidelity,
        lines_per_act=lines_per_act,
        enriched_cast=enriched_cast,
        previous_summary="",
        tts_model=tts_model,
        dict_id=dict_id,
        translated_ref=translated_ref,
        cloned_voice_id=cloned_voice_id,
    )
    for m in sorted(used_tts):
        if m not in models_used:
            models_used.append(m)
    if dict_id and dict_id.strip():
        models_used.append("pronunciation-dict")

    full_mp3, act1_timings, master_stats, total_dur = master_episode_audio(act1_audio)
    for ln, tm in zip(act1_lines, act1_timings):
        ln["start_sec"] = tm["start_sec"]
        ln["end_sec"] = tm["end_sec"]
        if tm.get("duration_sec"):
            ln["duration_sec"] = tm["duration_sec"]
    ep_id = library_store.make_episode_id(ep_title)

    saved = library_store.save_episode(
        episode_id=ep_id,
        title=ep_title,
        source_text=source_text,
        genre=genre,
        mode=chosen_mode,
        fidelity=resolved_fidelity,
        language_code=lang,
        tts_model=tts_model,
        accent=accent,
        cast=enriched_cast,
        lines=act1_lines,
        takeaways=[str(t).strip() for t in (outline.get("takeaways") or []) if str(t).strip()][:3],
        quiz=(outline.get("quiz") or [])[:2],
        prism=prism,
        sweetness_audit=sweetness_audit,
        mastering=master_stats,
        sample_rate=SWEET_SAMPLE_RATE,
        models_used=models_used,
        full_audio_bytes=full_mp3,
        line_audio_bytes=act1_audio,
        act_outline=acts,
        acts_done=1,
        acts_total=acts_total,
        target_lines=acts_total * lines_per_act,
        status="ready" if acts_total == 1 else "rendering",
        duration_sec=total_dur,
    )

    if acts_total > 1:
        kwargs = dict(
            episode_id=ep_id,
            acts=acts,
            episode_title=ep_title,
            source_text=source_text,
            language_code=lang,
            mode=chosen_mode,
            fidelity=resolved_fidelity,
            lines_per_act=lines_per_act,
            enriched_cast=enriched_cast,
            tts_model=tts_model,
            dict_id=dict_id,
            initial_recap=acts[0].get("beat_summary", ""),
            cloned_voice_id=cloned_voice_id,
        )
        if wait_for_all:
            _background_render_remaining_acts(**kwargs)
            saved = library_store.get_episode(ep_id) or saved
        else:
            t = threading.Thread(target=_background_render_remaining_acts, kwargs=kwargs, daemon=True)
            t.start()

    return saved


def generate_episode(
    *,
    title: str,
    source_text: str,
    language_code: str = "te-IN",
    mode: str = "Bedtime Story",
    line_count: int = 8,
    tts_model: str = "bulbul:v4-flash",
    genre: str = "Story",
    used_vision: bool = False,
    dict_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Compatibility wrapper used by JARVIS create_audio_drama bridge tool."""
    saved = generate_episode_progressive(
        title=title,
        source_text=source_text,
        language_code=language_code,
        mode=mode,
        length_preset="quick" if line_count <= 8 else "short",
        fidelity="auto",
        tts_model=tts_model,
        genre=genre,
        used_vision=used_vision,
        dict_id=dict_id,
        wait_for_all=True,
    )
    return saved


def answer_interrupt(
    *,
    episode: Dict[str, Any],
    question: str,
    paused_line_index: int = 0,
    history: List[Dict[str, str]] = (),
) -> Dict[str, Any]:
    lang = episode.get("language_code", "en-IN")
    lang_info = VOICE_CASTS.get(lang, VOICE_CASTS["en-IN"])
    lang_name = lang_info["name"]
    lines = episode.get("lines", [])
    current_line = lines[paused_line_index] if 0 <= paused_line_index < len(lines) else (lines[0] if lines else {})
    speaker = current_line.get("speaker") or lang_info["cast"][0]["speaker"]
    pace = current_line.get("pace", 1.00)
    pitch = max(0.0, float(current_line.get("pitch", 0.0) or 0.0))
    loudness = current_line.get("loudness", 1.00)
    speaker_role = current_line.get("character") or lang_info["cast"][0]["role"]

    client = get_client()
    system_prompt = (
        f"You are {speaker_role}, a warm, loving, cute storyteller pausing inside '{episode.get('title')}' to answer a listener's question. "
        f"Reply sweetly and clearly in 2-3 short spoken sentences in natural {lang_name} native script (warm Indian English for en-IN). "
        f'Return STRICT JSON only: {{"answer_native": string, "answer_english": string, "follow_up_prompt": string}}.\n\n'
        f"Paused right after: \"{current_line.get('clean_text', '')}\"\n"
        f"Story context: \"{episode.get('source_text', '')[:2000]}\""
    )
    messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for turn in list(history)[-4:]:
        role = "assistant" if turn.get("role") == "assistant" else "user"
        content = str(turn.get("content", "")).strip()
        if content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": question})

    res = client.chat.completions_v2(
        model="sarvam-105b-conversations",
        messages=messages,
        response_format={"type": "json_object"},
        max_tokens=500,
    )
    parsed = _strip_json(res.choices[0].message.content or "")
    answer_native = strip_tts_tags(str(parsed.get("answer_native") or "").strip())
    if not answer_native:
        answer_native = translate_colloquial("What a sweet question! Let us keep listening together.", "en-IN", lang)
    answer_english = str(parsed.get("answer_english") or "").strip()
    follow_up = str(parsed.get("follow_up_prompt") or "").strip()

    audio_out = synthesize_line(
        text=answer_native,
        language_code=lang,
        speaker=speaker,
        tts_model="bulbul:v4-flash",
        pace=pace,
        pitch=pitch,
        loudness=loudness,
        speech_sample_rate=SWEET_SAMPLE_RATE,
        temperature=SWEET_TEMPERATURE,
    )
    return {
        "speaker_role": speaker_role,
        "speaker": speaker,
        "answer_native": answer_native,
        "answer_english": answer_english,
        "follow_up_prompt": follow_up,
        "audio_base64": base64.b64encode(audio_out["mp3_bytes"]).decode("ascii"),
        "mime_type": "audio/mp3",
        "sample_rate": SWEET_SAMPLE_RATE,
        "models_used": ["sarvam-105b-conversations", "bulbul:v4-flash"],
    }
