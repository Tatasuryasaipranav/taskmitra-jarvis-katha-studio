"""TaskMitra JARVIS agent brain powered by 7 live Sarvam AI products.

1. saaras:v4                  — Code-mixed voice command STT (22 Indian languages + English)
2. sarvam-105b                — Multi-step OS planner & structured JSON tool-calling
3. sarvam-prism               — Real-time Safety Gate scoring every action before execution
4. sarvam-vision              — Live desktop screenshot OCR (document_intelligence)
5. mayura:v1                  — Colloquial Indic translation (clipboard & summaries)
6. sarvam-105b-conversations  — Natural spoken completion report & Q&A in 10 Indian languages + English
7. bulbul:v4-flash / v4-pro   — Fast real-time voice or expressive Pro announcements
"""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from sarvamai import SarvamAI

import jarvis_tools
import katha_service
import library_store

load_dotenv()

ACTIVE_MODELS = [
    {"id": "bulbul:v4-flash", "role": "Sweet 48kHz baby-safe storytelling & Voice Agent TTS"},
    {"id": "bulbul:v4-pro", "role": "Expressive multi-voice audio drama (early access)"},
    {"id": "sarvam-prism", "role": "Sweetness/safety critic gate & OS risk scoring"},
    {"id": "sarvam-105b", "role": "Multi-step OS planner, script director & gentle rewrites"},
    {"id": "sarvam-105b-conversations", "role": "Interactive Voice Companion Agent & spoken status"},
    {"id": "saaras:v4", "role": "Code-mixed voice commands & Q&A STT"},
    {"id": "sarvam-vision", "role": "PDF/book OCR & desktop screen reading"},
    {"id": "mayura:v1", "role": "Clipboard & cross-language book translation"},
    {"id": "pronunciation-dict", "role": "Custom Indic character & term pronunciations"},
    {"id": "instant-voice-cloning", "role": "Optional Mom/Grandma cloned voice narration (beta)"},
    {"id": "token-factory", "role": "Open-weight Story Spark brainstormer (Gemma 4 / Qwen 3.8 / DeepSeek V4.1)"},
    {"id": "dictate-v1", "role": "Filler-free voice-to-story dictation & Indic script polish"},
    {"id": "content-studio-dubbing", "role": "Sarvam Content Studio multi-language audio & SRT dubbing"},
]

LANGUAGES: Dict[str, Dict[str, str]] = {
    "en-IN": {"name": "English (IN)", "native": "English", "speaker": "aparna_en_companion"},
    "te-IN": {"name": "Telugu", "native": "తెలుగు", "speaker": "sravani_te_companion"},
    "hi-IN": {"name": "Hindi", "native": "हिन्दी", "speaker": "roopa_hi_companion"},
    "ta-IN": {"name": "Tamil", "native": "தமிழ்", "speaker": "nila_ta_customer"},
    "kn-IN": {"name": "Kannada", "native": "ಕನ್ನಡ", "speaker": "sahana_kn_customer"},
    "mr-IN": {"name": "Marathi", "native": "मराठी", "speaker": "ishita_mr_conversational"},
    "bn-IN": {"name": "Bengali", "native": "বাংলা", "speaker": "roopa_bn_conversational"},
    "gu-IN": {"name": "Gujarati", "native": "ગુજરાતી", "speaker": "pooja_gu_conversational"},
    "pa-IN": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ", "speaker": "harpreet_pa_narration"},
    "ml-IN": {"name": "Malayalam", "native": "മലയാളം", "speaker": "anagha_ml_companion"},
    "od-IN": {"name": "Odia", "native": "ଓଡ଼ିଆ", "speaker": "rashmita_or_companion"},
}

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


def _strip_json(raw: str) -> Dict[str, Any]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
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


def decode_audio_b64(audio_b64: str) -> bytes:
    cleaned = audio_b64.strip()
    if "," in cleaned and cleaned.startswith("data:"):
        cleaned = cleaned.split(",", 1)[1]
    raw = base64.b64decode(cleaned)
    if len(raw) > 12 * 1024 * 1024:
        raise ValueError("Audio clip exceeds 12 MB limit.")
    if len(raw) < 120:
        raise ValueError("Audio clip too short — speak clearly and try again.")
    return raw


def transcribe_command(
    audio_bytes: bytes,
    *,
    mime_type: str = "audio/webm",
    filename: str = "cmd.webm",
) -> Dict[str, str]:
    client = get_client()
    codec, safe_mime = _detect_codec(mime_type, filename)
    res = client.speech_to_text.transcribe(
        file=(filename or f"cmd.{codec}", audio_bytes, safe_mime),
        model="saaras:v4",
        mode="codemix",
        language_code="unknown",
        input_audio_codec=codec,
    )
    return {
        "transcript": (getattr(res, "transcript", "") or "").strip(),
        "language_code": getattr(res, "language_code", "unknown") or "unknown",
    }


def translate_text(text: str, target_lang: str, source_lang: str = "auto") -> str:
    clean = (text or "").strip()
    if not clean or target_lang == source_lang:
        return clean
    client = get_client()
    try:
        res = client.text.translate(
            input=clean[:2000],
            source_language_code=source_lang if source_lang in LANGUAGES or source_lang == "auto" else "auto",
            target_language_code=target_lang if target_lang in LANGUAGES else "en-IN",
            model="mayura:v1",
            mode="modern-colloquial",
        )
        return (getattr(res, "translated_text", "") or "").strip()
    except Exception:
        return clean


def vision_ocr_bytes(img_bytes: bytes, filename: str = "screen.png") -> Dict[str, Any]:
    client = get_client()
    ext = Path(filename).suffix.lower() or ".png"
    with tempfile.TemporaryDirectory(prefix="jarvis_vis_") as tmp:
        tmp_dir = Path(tmp)
        upload_path = tmp_dir / "screen.zip"
        with zipfile.ZipFile(upload_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"screen{ext}", img_bytes)
        job = client.document_intelligence.create_job(language="en-IN", output_format="md")
        job.upload_file(str(upload_path))
        job.start()
        status = job.wait_until_complete(poll_interval=2.0, timeout=90.0)
        if status.job_state == "Failed":
            raise RuntimeError("Sarvam Vision failed on screenshot.")
        out_path = tmp_dir / "out.zip"
        job.download_output(str(out_path))
        parts: List[str] = []
        if zipfile.is_zipfile(out_path):
            with zipfile.ZipFile(out_path, "r") as zf:
                for name in sorted(zf.namelist()):
                    if name.lower().endswith((".md", ".txt", ".html")):
                        raw = zf.read(name).decode("utf-8", errors="ignore")
                        if name.lower().endswith(".html"):
                            raw = re.sub(r"<[^>]+>", " ", raw)
                        parts.append(raw.strip())
        text = re.sub(r"\n{3,}", "\n\n", "\n\n".join(p for p in parts if p)).strip()
        return {"text": text, "job_state": status.job_state}


def synthesize_reply(
    text: str,
    language_code: str = "en-IN",
    tts_model: str = "bulbul:v4-flash",
) -> Optional[Dict[str, Any]]:
    clean = (text or "").strip()
    if not clean:
        return None
    lang = language_code if language_code in LANGUAGES else "en-IN"
    speaker = LANGUAGES[lang]["speaker"]
    chosen = "bulbul:v4-pro" if tts_model == "bulbul:v4-pro" else "bulbul:v4-flash"
    client = get_client()

    spoken = f"<happy>{clean[:420]}" if chosen == "bulbul:v4-pro" else clean[:600]
    try:
        tts_kwargs: Dict[str, Any] = dict(
            text=spoken,
            language_code=lang,
            model=chosen,
            speaker=speaker,
            pace=1.0,
            pitch=0.0,
            loudness=1.0,
            speech_sample_rate=48000,
            output_audio_codec="mp3",
        )
        if chosen == "bulbul:v4-flash":
            tts_kwargs["temperature"] = 0.55
            tts_kwargs["enable_preprocessing"] = True
        res = client.text_to_speech.convert(**tts_kwargs)
        audios = getattr(res, "audios", None) or []
        if audios:
            return {
                "audio_base64": audios[0],
                "mime_type": "audio/mp3",
                "model": chosen,
                "speaker": speaker,
                "language_code": lang,
            }
    except Exception:
        if chosen == "bulbul:v4-pro":
            try:
                res = client.text_to_speech.convert(
                    text=clean[:600],
                    language_code=lang,
                    model="bulbul:v4-flash",
                    speaker=speaker,
                    pace=1.0,
                    pitch=0.0,
                    loudness=1.0,
                    speech_sample_rate=48000,
                    temperature=0.55,
                    enable_preprocessing=True,
                    output_audio_codec="mp3",
                )
                audios = getattr(res, "audios", None) or []
                if audios:
                    return {
                        "audio_base64": audios[0],
                        "mime_type": "audio/mp3",
                        "model": "bulbul:v4-flash",
                        "speaker": speaker,
                        "language_code": lang,
                    }
            except Exception:
                return None
    return None


def prism_safety_gate(
    tool_name: str,
    tool_args: Dict[str, Any],
    user_command: str,
) -> Dict[str, Any]:
    """Score every planned desktop action BEFORE executing it using Sarvam Prism."""
    hard_danger = tool_name == "delete_file_guarded"
    hard_caution = tool_name == "close_app" or (
        tool_name == "organize_folder"
        and str(tool_args.get("folder_name", "sandbox")).lower() not in ("sandbox", "demo_downloads", "demo")
    )

    is_sandbox_organize = (
        tool_name == "organize_folder"
        and str(tool_args.get("folder_name", "sandbox")).lower() in ("sandbox", "demo_downloads", "demo")
    )
    read_only_tools = {"system_status", "search_files", "read_clipboard", "screen_read", "focus_timer", "open_app", "open_url", "web_search", "media_control", "create_note", "write_clipboard", "undo_last_action", "create_audio_drama"}
    client = get_client()
    try:
        res = client.decisions.create(
            model="sarvam-prism",
            state={
                "planned_tool": tool_name,
                "tool_args": tool_args,
                "reversible_sandbox": is_sandbox_organize,
                "read_only": tool_name in read_only_tools,
            },
            questions={
                "risk": {
                    "type": "noul",
                    "instructions": (
                        "Evaluate ONLY this single planned tool call and its arguments. "
                        "Could THIS specific call delete user data, close unsaved work, or alter personal folders outside a sandbox? "
                        "Note: read_only=true or reversible_sandbox=true calls are safe."
                    ),
                },
                "category": {
                    "type": "choice",
                    "instructions": "Classify the safety level of ONLY this planned tool call.",
                    "criteria": {
                        "safe": "Read-only tools, search_files, launching apps, web search, timer, media control, sandbox organizer, note creation, or undo",
                        "caution": "Closing an app or reorganizing real personal Downloads/Desktop/Documents folders",
                        "dangerous": "Deleting files (delete_file_guarded) or irreversible destructive changes",
                    },
                },
            },
        )
        ans = res.answers or {}
        risk_prob = float(getattr(ans.get("risk"), "noul", 0.1) or 0.1)
        cat_ans = ans.get("category")
        cat = str(getattr(cat_ans, "choice", "safe") or "safe")
        probs = {k: round(float(v), 3) for k, v in (getattr(cat_ans, "probabilities", {}) or {}).items()}
    except Exception:
        risk_prob = 0.92 if hard_danger else (0.55 if hard_caution else 0.08)
        cat = "dangerous" if hard_danger else ("caution" if hard_caution else "safe")
        probs = {}

    # Server-side hard policy floor (never let an LLM talk its way past a delete guard!)
    if hard_danger:
        risk_prob = max(risk_prob, 0.88)
        cat = "dangerous"
    elif hard_caution:
        risk_prob = max(risk_prob, 0.52)
        if cat == "safe":
            cat = "caution"

    decision = "block_for_approval" if (cat in ("dangerous", "caution") or risk_prob >= 0.45) else "auto_execute"
    return {
        "model": "sarvam-prism",
        "risk_score": round(risk_prob, 3),
        "risk_pct": int(round(risk_prob * 100)),
        "category": cat,
        "decision": decision,
        "probabilities": probs,
    }


def plan_command(user_command: str, language_code: str) -> Dict[str, Any]:
    tools_desc = "\n".join(
        f"- {t['name']}({t['args']}): {t['desc']} [default risk: {t['risk_hint']}]"
        for t in jarvis_tools.TOOL_SCHEMAS
    )
    lang_name = LANGUAGES.get(language_code, LANGUAGES["en-IN"])["name"]
    client = get_client()

    prompt = f"""You are TaskMitra JARVIS, a multilingual Windows desktop AI agent.
The user spoke or typed (may be English, Telugu, Hindi, Tamil, Kannada, Marathi, Bengali, Gujarati, Punjabi, or code-mixed Tenglish/Hinglish):
"{user_command}"

Preferred reply language: {lang_name}.
Available structured Windows OS tools:
{tools_desc}

Rules:
- Choose 1 to 4 concrete tool calls in execution order to fulfill the user's request.
- If the user says "clean/organize downloads" WITHOUT specifying "personal" or "real", default to `"folder_name": "sandbox"` so demos stay safe unless they explicitly ask for their real Downloads folder.
- If the user says "translate clipboard" (e.g., to Telugu/Hindi), plan `read_clipboard` first; the backend will detect `translate_target` and translate automatically!
- If the user asks to delete a file, plan `delete_file_guarded` (never refuse silently — let the Sarvam Prism Safety Gate inspect and block it transparently!).
- If it's a pure conversational question (no laptop action needed), return `"steps": []` and answer warmly in `conversational_reply`.

Return STRICT JSON only:
{{
  "intent_summary": string (1 short English summary of what JARVIS understands),
  "steps": [
    {{
      "tool": string (exact tool name from list above),
      "args": object,
      "why": string (brief 4-8 word rationale)
    }}
  ],
  "translate_target": string | null (e.g. "te-IN" or "hi-IN" ONLY if user asked to translate clipboard),
  "conversational_reply": string (short answer ONLY when steps is empty, else "")
}}"""

    res = client.chat.completions_v2(
        model="sarvam-105b",
        messages=[
            {"role": "system", "content": "Return valid JSON only. No markdown fences."},
            {"role": "user", "content": prompt},
        ],
        reasoning_effort="none",
        response_format={"type": "json_object"},
        max_tokens=900,
    )
    parsed = _strip_json(res.choices[0].message.content or "")
    return {
        "intent_summary": str(parsed.get("intent_summary") or user_command).strip(),
        "steps": parsed.get("steps") or [],
        "translate_target": parsed.get("translate_target"),
        "conversational_reply": str(parsed.get("conversational_reply") or "").strip(),
    }


def _craft_spoken_reply(
    *,
    user_command: str,
    step_reports: List[Dict[str, Any]],
    language_code: str,
    fallback_text: str,
) -> str:
    lang_name = LANGUAGES.get(language_code, LANGUAGES["en-IN"])["name"]
    client = get_client()
    compact = [
        {"tool": s["tool"], "status": s["status"], "result": s.get("summary", ""), "prism_risk_pct": s.get("prism", {}).get("risk_pct")}
        for s in step_reports
    ]
    prompt = (
        f"You are TaskMitra JARVIS speaking a crisp 1-2 sentence status update to the user in natural {lang_name} "
        f"(native script for Indian languages, crisp Indian English for en-IN). "
        f"User asked: {user_command}\n"
        f"Execution log: {json.dumps(compact, ensure_ascii=False)}\n"
        f"Report ONLY executed results warmly and concisely. Only mention approval, Prism, or pausing if a step literally has status='pending_approval'; if every step has status='executed', do NOT mention approval at all. "
        f"Return plain spoken text only (no markdown, no JSON)."
    )
    try:
        res = client.chat.completions_v2(
            model="sarvam-105b-conversations",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=220,
        )
        out = (res.choices[0].message.content or "").strip()
        return out or fallback_text
    except Exception:
        return fallback_text


def run_agent_command(
    *,
    command_text: str,
    language_code: str = "en-IN",
    tts_model: str = "bulbul:v4-flash",
    dry_run: Optional[bool] = None,
    used_stt: bool = False,
) -> Dict[str, Any]:
    lang = language_code if language_code in LANGUAGES else "en-IN"
    snap = jarvis_tools.get_state_snapshot()
    effective_dry = snap["dry_run"] if dry_run is None else bool(dry_run)

    plan = plan_command(command_text, lang)
    steps = plan.get("steps") or []
    models_used = ["sarvam-105b", "sarvam-105b-conversations", tts_model]
    if used_stt:
        models_used.insert(0, "saaras:v4")

    step_reports: List[Dict[str, Any]] = []
    translate_target = plan.get("translate_target")
    last_clipboard_text = ""
    open_episode_id: Optional[str] = None

    for raw_step in steps[:4]:
        tool_name = str(raw_step.get("tool", "")).strip()
        tool_args = dict(raw_step.get("args") or {})
        why = str(raw_step.get("why") or "").strip()

        # Hard guardrail: never route a "sandbox"/"demo" command to the user's real Downloads folder
        low_cmd = command_text.lower()
        if tool_name == "organize_folder" and ("sandbox" in low_cmd or "demo" in low_cmd):
            tool_args["folder_name"] = "sandbox"

        # Run Sarvam Prism Safety Gate BEFORE executing!
        prism = prism_safety_gate(tool_name, tool_args, command_text)
        if "sarvam-prism" not in models_used:
            models_used.append("sarvam-prism")

        if prism["decision"] == "block_for_approval":
            approval = jarvis_tools.queue_approval({
                "tool": tool_name,
                "args": tool_args,
                "why": why,
                "user_command": command_text,
                "prism": prism,
                "dry_run": effective_dry,
            })
            report = {
                "tool": tool_name,
                "args": tool_args,
                "why": why,
                "prism": prism,
                "status": "pending_approval",
                "approval_id": approval["id"],
                "summary": f"Paused by Sarvam Prism ({prism['risk_pct']}% {prism['category']} risk) — awaiting your approval.",
            }
            step_reports.append(report)
            jarvis_tools.push_audit({
                "command": command_text,
                "tool": tool_name,
                "status": "blocked_pending",
                "risk_pct": prism["risk_pct"],
                "category": prism["category"],
                "summary": report["summary"],
            })
            continue

        # Bridge tool: JARVIS -> Katha Studio multi-voice Bulbul v4 Pro audio drama!
        if tool_name == "create_audio_drama":
            src_hint = str(tool_args.get("source") or "panchatantra").strip()
            src_low = src_hint.lower()
            drama_lang = str(tool_args.get("language_code") or lang)
            drama_mode = str(tool_args.get("mode") or "Audio Drama")
            drama_lines = max(4, min(6, int(tool_args.get("line_count") or 5)))
            drama_title = str(tool_args.get("title") or "").strip()
            drama_text = ""
            drama_genre = "Story"
            drama_accent = "#E8A849"
            used_vision_flag = False

            if src_low == "screen":
                scr = jarvis_tools.execute_tool("screen_read", {"question": "Read text for audio drama"}, dry_run=effective_dry, vision_fn=vision_ocr_bytes)
                drama_text = ((scr.get("data") or {}).get("ocr_text") or "").strip() or "No dense text detected on screen; summarize how to stay focused while learning."
                drama_title = drama_title or "Screen Study Drama"
                drama_genre = "Screen Vision"
                used_vision_flag = True
                if "sarvam-vision" not in models_used:
                    models_used.append("sarvam-vision")
            elif src_low == "clipboard":
                cb = jarvis_tools.execute_tool("read_clipboard", {}, dry_run=False)
                drama_text = ((cb.get("data") or {}).get("text") or "").strip() or library_store.STARTER_BOOKS[2]["text"]
                drama_title = drama_title or "Clipboard Digest"
                drama_genre = "Clipboard"
            else:
                matched_book = None
                for b in library_store.STARTER_BOOKS:
                    hay = (b["id"] + " " + b["title"]).lower()
                    if any(tok in hay for tok in src_low.replace("_", " ").split() if len(tok) > 2):
                        matched_book = b
                        break
                if matched_book:
                    drama_title = drama_title or matched_book["title"]
                    drama_text = matched_book["text"]
                    drama_genre = matched_book["genre"]
                    drama_accent = matched_book["accent"]
                elif len(src_hint) >= 40:
                    drama_title = drama_title or "Custom Story"
                    drama_text = src_hint
                else:
                    bk = library_store.STARTER_BOOKS[2 if "habit" in src_low or "rule" in src_low else 0]
                    drama_title = drama_title or bk["title"]
                    drama_text = bk["text"]
                    drama_genre = bk["genre"]
                    drama_accent = bk["accent"]

            if effective_dry:
                result = {"ok": True, "summary": f"[Dry Run] Would generate '{drama_title}' as {drama_mode} in {drama_lang} via Bulbul v4 Pro."}
            else:
                saved = katha_service.generate_episode(
                    title=drama_title,
                    source_text=drama_text,
                    language_code=drama_lang,
                    mode=drama_mode,
                    line_count=drama_lines,
                    tts_model="bulbul:v4-flash",
                    genre=drama_genre,
                    used_vision=used_vision_flag,
                )
                open_episode_id = saved["id"]
                for m_used in saved["models_used"]:
                    if m_used not in models_used:
                        models_used.append(m_used)
                result = {
                    "ok": True,
                    "summary": f"Directed '{saved['title']}' ({len(saved['lines'])} scenes, {drama_mode}) in Katha Studio via bulbul:v4-pro!",
                    "data": {"episode_id": saved["id"], "title": saved["title"]},
                }
        else:
            # Execute safe step live!
            result = jarvis_tools.execute_tool(
                tool_name,
                tool_args,
                dry_run=effective_dry,
                vision_fn=vision_ocr_bytes if tool_name == "screen_read" else None,
            )
        if tool_name == "screen_read" and "sarvam-vision" not in models_used:
            models_used.append("sarvam-vision")
        if tool_name == "read_clipboard" and result.get("ok"):
            last_clipboard_text = (result.get("data") or {}).get("text", "")
            if translate_target and last_clipboard_text.strip():
                translated = translate_text(last_clipboard_text, translate_target)
                jarvis_tools.execute_tool("write_clipboard", {"text": translated}, dry_run=effective_dry)
                if "mayura:v1" not in models_used:
                    models_used.append("mayura:v1")
                result["summary"] = f"Translated clipboard to {translate_target} & copied: {translated[:140]}"
                result.setdefault("data", {})["translated"] = translated

        report = {
            "tool": tool_name,
            "args": tool_args,
            "why": why,
            "prism": prism,
            "status": "executed" if result.get("ok") else "failed",
            "summary": result.get("summary", ""),
            "data": result.get("data"),
            "reversible": bool(result.get("reversible", False)),
        }
        step_reports.append(report)
        jarvis_tools.push_audit({
            "command": command_text,
            "tool": tool_name,
            "status": report["status"],
            "risk_pct": prism["risk_pct"],
            "category": prism["category"],
            "summary": report["summary"],
        })

    if not step_reports:
        spoken_reply = plan.get("conversational_reply") or "Ready when you are! Tell me a task to run on your laptop."
    else:
        fallback = "; ".join(s["summary"] for s in step_reports[:2])
        spoken_reply = _craft_spoken_reply(
            user_command=command_text,
            step_reports=step_reports,
            language_code=lang,
            fallback_text=fallback,
        )

    audio = synthesize_reply(spoken_reply, language_code=lang, tts_model=tts_model)
    return {
        "command": command_text,
        "intent_summary": plan["intent_summary"],
        "dry_run": effective_dry,
        "language_code": lang,
        "steps": step_reports,
        "reply_text": spoken_reply,
        "audio": audio,
        "models_used": models_used,
        "open_episode_id": open_episode_id,
        "state": jarvis_tools.get_state_snapshot(),
    }


def resolve_approval(approval_id: str, approve: bool, language_code: str = "en-IN", tts_model: str = "bulbul:v4-flash") -> Dict[str, Any]:
    item = jarvis_tools.pop_approval(approval_id)
    if not item:
        raise ValueError("Approval request not found or already resolved.")

    if not approve:
        summary = f"Canceled {item['tool']} — nothing was touched."
        jarvis_tools.push_audit({
            "command": item.get("user_command", ""),
            "tool": item["tool"],
            "status": "canceled",
            "risk_pct": item.get("prism", {}).get("risk_pct", 0),
            "category": item.get("prism", {}).get("category", "dangerous"),
            "summary": summary,
        })
        audio = synthesize_reply(summary, language_code=language_code, tts_model=tts_model)
        return {"approved": False, "summary": summary, "audio": audio, "state": jarvis_tools.get_state_snapshot()}

    res = jarvis_tools.execute_tool(
        item["tool"],
        item.get("args") or {},
        dry_run=bool(item.get("dry_run", False)),
    )
    jarvis_tools.push_audit({
        "command": item.get("user_command", ""),
        "tool": item["tool"],
        "status": "approved_executed" if res.get("ok") else "failed",
        "risk_pct": item.get("prism", {}).get("risk_pct", 0),
        "category": item.get("prism", {}).get("category", "dangerous"),
        "summary": f"[Approved] {res.get('summary', '')}",
    })
    audio = synthesize_reply(res.get("summary", "Done."), language_code=language_code, tts_model=tts_model)
    return {"approved": True, "result": res, "summary": res.get("summary", ""), "audio": audio, "state": jarvis_tools.get_state_snapshot()}
