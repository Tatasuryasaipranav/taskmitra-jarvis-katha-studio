"""TaskMitra JARVIS × Katha Studio — Unified Sovereign Indic AI Workspace.

Sarvam AI Year-End Hackathon · Resolution 05: Stop Procrastinating
Integrates 13 live Sarvam AI products (incl. early-access bulbul:v4-pro, dictate-v1, Content Studio dubbing, token-factory, instant-voice-cloning, pronunciation dictionary & cinema gapless 48 kHz mastering).

Run with:
    python app.py
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Optional

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import focus_sprint
import internal_audit
import jarvis_agent
import jarvis_tools
import katha_service
import library_store
import samvaad_bridge

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="TaskMitra JARVIS × Katha Studio",
    description="Resolution 05: Stop Procrastinating — Focus Sprint execution coach + sweet 48kHz multi-voice Indic audio studio + Prism-guarded voice OS (13 Sarvam AI products, 10 Indian languages + EN).",
    version="3.0.0",
)

_MAX_AUDIO_B64_CHARS = 16_000_000  # ~12 MB raw audio
_MAX_UPLOAD_BYTES = 15 * 1024 * 1024
_MAX_VISION_FILES = 10
_MAX_VISION_TOTAL_BYTES = 25 * 1024 * 1024
_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{3,80}$")

_FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">'
    '<defs><linearGradient id="g" x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#E8A849"/><stop offset="1" stop-color="#22D3EE"/></linearGradient></defs>'
    '<rect width="40" height="40" rx="12" fill="url(#g)"/>'
    '<path d="M12 24V16M17 28V12M22.5 25.5V14.5M28 22.5V17.5" stroke="#0B0F17" stroke-width="2.6" stroke-linecap="round"/></svg>'
)


def _safe_error_detail(prefix: str, exc: Exception) -> str:
    """Return a clean user-facing error message without leaking raw HTTP headers or SDK trace internals."""
    status = getattr(exc, "status_code", None)
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        msg = body.get("message") or (body.get("error") or {}).get("message")
        if msg:
            return f"{prefix}: {str(msg)[:160]}"
    raw = str(exc or "").strip()
    if "headers:" in raw or "status_code:" in raw:
        return f"{prefix} (upstream status {status})." if status else f"{prefix}: upstream API error."
    return f"{prefix}: {raw[:180]}" if raw else f"{prefix}."


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "microphone=(self)")
    return resp


@app.on_event("startup")
def _start_internal_audit():
    internal_audit.start_scheduler()


class CommandRequest(BaseModel):
    text: str = Field("", max_length=1200)
    audio_base64: Optional[str] = Field(None, max_length=_MAX_AUDIO_B64_CHARS)
    audio_mime: str = "audio/webm"
    audio_filename: str = "command.webm"
    language_code: str = "en-IN"
    tts_model: str = "bulbul:v4-flash"
    dry_run: Optional[bool] = None


class ApprovalDecisionRequest(BaseModel):
    approve: bool
    language_code: str = "en-IN"
    tts_model: str = "bulbul:v4-flash"


class DryRunRequest(BaseModel):
    dry_run: bool


class GenerateEpisodeRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    source_text: str = Field(..., min_length=3, max_length=12000)
    language_code: str = "te-IN"
    mode: str = "Bedtime Story"
    length_preset: str = "full"
    fidelity: str = "auto"
    tts_model: str = "bulbul:v4-flash"
    genre: str = "Story"
    accent: str = "#E8A849"
    used_vision: bool = False
    dict_id: Optional[str] = None
    cloned_voice_id: Optional[str] = None


class SpeakStreamRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1800)
    speaker: Optional[str] = None
    language_code: Optional[str] = None


class InterruptRequest(BaseModel):
    question: str = Field("", max_length=800)
    audio_base64: Optional[str] = Field(None, max_length=_MAX_AUDIO_B64_CHARS)
    audio_mime: str = "audio/webm"
    audio_filename: str = "ask.webm"
    paused_line_index: int = 0
    history: List[Dict[str, str]] = Field(default_factory=list)


class QuizSubmitRequest(BaseModel):
    answers: List[int] = Field(default_factory=list)


class PronunciationDictRequest(BaseModel):
    language_code: str = "te-IN"
    entries: Dict[str, str] = Field(default_factory=dict)


class BrainstormRequest(BaseModel):
    theme: str = Field("cute animals or kitchen vegetables", max_length=240)
    language_code: str = "te-IN"
    model: str = "gemma4"


class DictateRequest(BaseModel):
    audio_base64: str = Field(..., min_length=16, max_length=_MAX_AUDIO_B64_CHARS)
    audio_mime: str = "audio/webm"
    audio_filename: str = "dictate.webm"
    language_code: str = "auto"


class DubEpisodeRequest(BaseModel):
    target_language_code: str = "hi-IN"


class FocusPlanRequest(BaseModel):
    goal: str = Field(..., min_length=3, max_length=600)
    hours_available: float = Field(2.0, ge=0.5, le=12.0)
    language_code: str = "en-IN"
    model: str = "sarvam-105b"


class FocusReplanRequest(BaseModel):
    goal: str = Field(..., min_length=1, max_length=600)
    remaining_sprints: List[Dict] = Field(default_factory=list)
    minutes_left: int = Field(45, ge=15, le=360)
    language_code: str = "en-IN"
    reason: str = Field("fell behind", max_length=120)


@app.get("/api/audit/status")
def audit_status():
    return internal_audit.get_audit_status()


@app.post("/api/audit/run")
def audit_run_now():
    report = internal_audit.run_audit(trigger="manual")
    return {"report": report, "status": internal_audit.get_audit_status()}


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": "3.0.0",
        "release_status": "Shipped",
        "app": "TaskMitra JARVIS × Katha Studio",
        "track": "Resolution 05: Stop Procrastinating",
        "api_key_configured": jarvis_agent.is_api_key_configured(),
        "models": jarvis_agent.ACTIVE_MODELS,
        "languages": [
            {"code": code, "name": info["name"], "native": info["native"]}
            for code, info in jarvis_agent.LANGUAGES.items()
        ],
    }


# ── JARVIS OS Core ──────────────────────────────────────────────────────────
@app.get("/api/telemetry")
def telemetry():
    return jarvis_tools.get_system_telemetry()


@app.get("/api/state")
def get_state():
    return jarvis_tools.get_state_snapshot()


@app.post("/api/settings/dry-run")
def toggle_dry_run(payload: DryRunRequest):
    return jarvis_tools.set_dry_run(payload.dry_run)


@app.post("/api/sandbox/seed")
def seed_sandbox():
    res = jarvis_tools.seed_messy_sandbox()
    return {**res, "state": jarvis_tools.get_state_snapshot()}


@app.post("/api/agent/command")
def agent_command(payload: CommandRequest):
    text = payload.text.strip()
    used_stt = False
    try:
        if payload.audio_base64:
            raw = jarvis_agent.decode_audio_b64(payload.audio_base64)
            stt = jarvis_agent.transcribe_command(raw, mime_type=payload.audio_mime, filename=payload.audio_filename)
            text = stt["transcript"]
            used_stt = True
        if not text:
            raise HTTPException(status_code=400, detail="Please speak or type a command first.")
        return jarvis_agent.run_agent_command(
            command_text=text,
            language_code=payload.language_code,
            tts_model=payload.tts_model,
            dry_run=payload.dry_run,
            used_stt=used_stt,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("JARVIS error", exc)) from exc


@app.post("/api/agent/approve/{approval_id}")
def approve_action(approval_id: str, payload: ApprovalDecisionRequest):
    try:
        return jarvis_agent.resolve_approval(
            approval_id,
            approve=payload.approve,
            language_code=payload.language_code,
            tts_model=payload.tts_model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Approval error: {str(exc)[:220]}") from exc


@app.post("/api/agent/undo")
def undo_action():
    res = jarvis_tools.undo_last_action()
    return {**res, "state": jarvis_tools.get_state_snapshot()}


@app.get("/api/screen/latest")
def latest_screen():
    if not jarvis_tools.SCREENSHOT_PATH.exists():
        raise HTTPException(status_code=404, detail="No screenshot captured yet.")
    return FileResponse(jarvis_tools.SCREENSHOT_PATH, media_type="image/png")


# ── Katha Studio (Audio Drama Theater + Sarvam Vision + Pronunciation Dict) ─
@app.get("/api/katha/library")
def get_library():
    snap = library_store.get_library_snapshot()
    snap["dictionaries"] = katha_service.list_pronunciation_dicts()
    snap["cloned_voices"] = katha_service.list_cloned_voices()
    snap["voice_agent"] = katha_service.get_voice_agent_status()
    snap["token_factory_models"] = katha_service.TOKEN_FACTORY_MODELS
    return snap


@app.post("/api/katha/brainstorm")
def brainstorm_stories(payload: BrainstormRequest):
    try:
        return katha_service.spark_story_ideas(
            theme=payload.theme,
            language_code=payload.language_code,
            model=payload.model,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("Token Factory brainstorm failed", exc)) from exc


@app.post("/api/katha/dictate")
def dictate_story(payload: DictateRequest):
    """Sarvam Dictate API: converts spoken ideas into clean, filler-free finished text."""
    try:
        raw = katha_service.decode_audio_payload(payload.audio_base64)
        return katha_service.dictate_story_text(
            raw,
            mime_type=payload.audio_mime,
            filename=payload.audio_filename,
            language_code=payload.language_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("Sarvam Dictate failed", exc)) from exc


@app.post("/api/katha/episodes/{episode_id}/dub")
def dub_episode(episode_id: str, payload: DubEpisodeRequest):
    """Sarvam Content Studio Dubbing API: dub an episode MP3 + SRT into another Indian language."""
    ep = library_store.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    try:
        return katha_service.create_episode_dub_job(
            episode=ep,
            target_language_code=payload.target_language_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("Content Studio dubbing failed", exc)) from exc


@app.get("/api/katha/dub/{job_id}")
def dub_status(job_id: str):
    if not _SAFE_ID_RE.fullmatch(job_id):
        raise HTTPException(status_code=400, detail="Invalid dubbing job ID.")
    try:
        return katha_service.get_dubbing_job_status(job_id)
    except Exception as exc:
        sc = getattr(exc, "status_code", None)
        code = 404 if sc in (400, 404) else 502
        raise HTTPException(status_code=code, detail=_safe_error_detail("Dubbing status error", exc)) from exc


@app.get("/api/katha/voice-agent/status")
def voice_agent_status():
    status = katha_service.get_voice_agent_status()
    status["samvaad_bridge"] = samvaad_bridge.get_samvaad_bridge_status()
    return status


@app.get("/api/katha/voice-agent/samvaad")
def samvaad_bridge_status():
    return samvaad_bridge.build_samvaad_session_blueprint()


# ── Resolution 05: Stop Procrastinating — Focus Sprint Coach ────────────────
@app.post("/api/focus/plan")
def create_focus_plan(payload: FocusPlanRequest):
    try:
        return focus_sprint.plan_focus_sprint(
            goal=payload.goal,
            hours_available=payload.hours_available,
            language_code=payload.language_code,
            model=payload.model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("Focus Sprint planning failed", exc)) from exc


@app.post("/api/focus/replan")
def adjust_focus_plan(payload: FocusReplanRequest):
    try:
        return focus_sprint.replan_focus_sprint(
            goal=payload.goal,
            remaining_sprints=payload.remaining_sprints,
            minutes_left=payload.minutes_left,
            language_code=payload.language_code,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("Focus Sprint replanning failed", exc)) from exc


@app.get("/api/katha/voices")
def list_cloned_voices():
    return {"voices": katha_service.list_cloned_voices()}


@app.post("/api/katha/voices/clone")
async def clone_family_voice(
    file: UploadFile = File(...),
    name: str = Form("Mom Storyteller"),
    language_code: str = Form("te-IN"),
    consent: bool = Form(False),
):
    if not consent:
        raise HTTPException(status_code=400, detail="Please confirm you have permission to clone this voice.")
    try:
        raw = await file.read(_MAX_UPLOAD_BYTES + 1)
        if len(raw) > _MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Voice sample must be 15 MB or smaller.")
        created = katha_service.create_cloned_voice(
            audio_bytes=raw,
            filename=file.filename or "voice.wav",
            name=name,
            language_code=language_code,
        )
        return {**created, "voices": katha_service.list_cloned_voices()}
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("Voice cloning failed", exc)) from exc


@app.delete("/api/katha/voices/{voice_id}")
def remove_cloned_voice(voice_id: str):
    katha_service.delete_cloned_voice(voice_id)
    return {"voices": katha_service.list_cloned_voices()}


@app.post("/api/katha/episodes/{episode_id}/speak-stream")
def speak_stream(episode_id: str, payload: SpeakStreamRequest):
    ep = library_store.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    lang = payload.language_code or ep.get("language_code", "te-IN")
    speaker = payload.speaker or (ep.get("cast") or [{}])[0].get("speaker") or "sravani_te_companion"
    return StreamingResponse(
        katha_service.synthesize_stream_chunks(text=payload.text, language_code=lang, speaker=speaker),
        media_type="audio/mpeg",
    )


@app.post("/api/katha/pronunciation")
def create_pronunciation(payload: PronunciationDictRequest):
    try:
        created = katha_service.create_pronunciation_dict(payload.language_code, payload.entries)
        return {**created, "dictionaries": katha_service.list_pronunciation_dicts()}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Pronunciation dict failed: {str(exc)[:220]}") from exc


@app.delete("/api/katha/pronunciation/{dict_id}")
def remove_pronunciation(dict_id: str):
    katha_service.delete_pronunciation_dict(dict_id)
    return {"dictionaries": katha_service.list_pronunciation_dicts()}


@app.post("/api/katha/vision/extract")
async def extract_book_page(
    files: List[UploadFile] = File(...),
    language_code: str = Form("en-IN"),
):
    if len(files) > _MAX_VISION_FILES:
        raise HTTPException(status_code=400, detail=f"Upload up to {_MAX_VISION_FILES} pages at once.")
    try:
        pairs = []
        total_bytes = 0
        for f in files:
            raw = await f.read(_MAX_UPLOAD_BYTES + 1)
            if len(raw) > _MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="Each uploaded file must be 15 MB or smaller.")
            total_bytes += len(raw)
            if total_bytes > _MAX_VISION_TOTAL_BYTES:
                raise HTTPException(status_code=413, detail="Combined upload size must be 25 MB or smaller.")
            if raw:
                pairs.append((f.filename or "page.png", raw))
        return katha_service.extract_books_with_vision(pairs, language_code=language_code)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=_safe_error_detail("Sarvam Vision failed", exc)) from exc


@app.post("/api/katha/episodes/generate")
def create_episode(payload: GenerateEpisodeRequest):
    try:
        saved = katha_service.generate_episode_progressive(
            title=payload.title.strip(),
            source_text=payload.source_text.strip(),
            language_code=payload.language_code,
            mode=payload.mode,
            length_preset=payload.length_preset,
            fidelity=payload.fidelity,
            tts_model=payload.tts_model,
            genre=payload.genre,
            accent=payload.accent,
            used_vision=payload.used_vision,
            dict_id=payload.dict_id,
            cloned_voice_id=payload.cloned_voice_id,
            wait_for_all=bool(os.getenv("VERCEL")),
        )
        return {"episode": saved, "library": library_store.get_library_snapshot()}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Episode generation failed: {str(exc)[:240]}") from exc


@app.get("/api/episodes/{episode_id}")
@app.get("/api/katha/episodes/{episode_id}")
def get_episode(episode_id: str):
    ep = library_store.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    return {"episode": ep}


def _safe_dl_name(ep_id: str, ext: str) -> str:
    clean = "".join(ch if ch.isascii() and (ch.isalnum() or ch in "-_") else "_" for ch in ep_id).strip("_") or "katha_episode"
    return f"{clean}{ext}"


@app.get("/api/episodes/{episode_id}/audio")
@app.get("/api/katha/episodes/{episode_id}/audio")
def get_full_audio(episode_id: str, request: Request):
    path = library_store.get_episode_audio_path(episode_id, line_index=None)
    if not path:
        raise HTTPException(status_code=404, detail="Episode audio not found.")
    size = path.stat().st_size
    if size <= 4_000_000 and not request.headers.get("range"):
        return FileResponse(path, media_type="audio/mpeg", filename=_safe_dl_name(episode_id, ".mp3"))

    # Streamed response (supports HTTP 206 Range seeking & bypasses Vercel 4.5 MB body cap)
    rng = request.headers.get("range")
    start, end = 0, size - 1
    status_code = 200
    if rng and rng.startswith("bytes="):
        parts = rng[6:].split("-", 1)
        try:
            start = int(parts[0]) if parts[0] else 0
            end = int(parts[1]) if len(parts) > 1 and parts[1] else size - 1
            start = max(0, min(start, size - 1))
            end = max(start, min(end, size - 1))
            status_code = 206
        except ValueError:
            start, end = 0, size - 1
    # Cap non-ranged serverless chunks naturally via streaming iterator
    length = end - start + 1

    def _iter_file():
        with path.open("rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(65536, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Content-Disposition": f'inline; filename="{_safe_dl_name(episode_id, ".mp3")}"',
    }
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(_iter_file(), status_code=status_code, media_type="audio/mpeg", headers=headers)


@app.get("/api/episodes/{episode_id}/lines/{line_index}/audio")
@app.get("/api/katha/episodes/{episode_id}/lines/{line_index}/audio")
def get_line_audio(episode_id: str, line_index: int):
    path = library_store.get_episode_audio_path(episode_id, line_index=line_index)
    if not path:
        raise HTTPException(status_code=404, detail="Line audio not found.")
    return FileResponse(path, media_type="audio/mpeg")


@app.get("/api/katha/episodes/{episode_id}/script")
def export_script(episode_id: str):
    ep = library_store.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    lines_txt = [f"{ep['title']} ({ep['language_name']} · {ep['mode']})", ""]
    for ln in ep.get("lines", []):
        lines_txt.append(f"[{ln['character']} · {ln.get('emotion_label', '')}] {ln.get('performed_text', ln['clean_text'])}")
        if ln.get("english_meaning"):
            lines_txt.append(f"  EN: {ln['english_meaning']}")
        lines_txt.append("")
    return Response(
        content="\n".join(lines_txt),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{episode_id}_script.txt"'},
    )


@app.post("/api/katha/episodes/{episode_id}/interrupt")
def interrupt_episode(episode_id: str, payload: InterruptRequest):
    ep = library_store.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    question = payload.question.strip()
    models_used: List[str] = []
    try:
        if payload.audio_base64:
            raw = katha_service.decode_audio_payload(payload.audio_base64)
            stt = katha_service.transcribe_audio(raw, mime_type=payload.audio_mime, filename=payload.audio_filename)
            question = stt["transcript"]
            models_used.append("saaras:v4")
        if not question:
            raise HTTPException(status_code=400, detail="Please ask a question by voice or text.")
        answer = katha_service.answer_interrupt(
            episode=ep,
            question=question,
            paused_line_index=payload.paused_line_index,
            history=payload.history,
        )
        answer["models_used"] = models_used + answer["models_used"]
        library_store.append_qa(episode_id, question, answer)
        return {"question": question, "answer": answer}
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Voice Q&A failed: {str(exc)[:220]}") from exc


@app.post("/api/katha/episodes/{episode_id}/quiz")
def submit_quiz(episode_id: str, payload: QuizSubmitRequest):
    ep = library_store.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    quiz = ep.get("quiz") or []
    score = 0
    results = []
    for idx, q in enumerate(quiz):
        chosen = payload.answers[idx] if idx < len(payload.answers) else -1
        correct = int(q.get("correct_index", 0))
        ok = chosen == correct
        if ok:
            score += 1
        results.append({"index": idx, "chosen": chosen, "correct": correct, "ok": ok, "explanation": q.get("explanation", "")})
    updated = library_store.record_quiz_completion(episode_id, score, len(quiz))
    return {"score": score, "total": len(quiz), "results": results, "stats": updated["stats"]}


@app.delete("/api/katha/episodes/{episode_id}")
def delete_episode(episode_id: str):
    if not library_store.delete_episode(episode_id):
        raise HTTPException(status_code=404, detail="Episode not found.")
    return {"library": library_store.get_library_snapshot()}


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    return Response(content=_FAVICON_SVG, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/manifest.webmanifest", include_in_schema=False)
def serve_manifest():
    return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/robots.txt", include_in_schema=False)
def serve_robots():
    return Response(content="User-agent: *\nAllow: /\n", media_type="text/plain")


@app.get("/")
def serve_home():
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    print("TaskMitra JARVIS × Katha Studio running at http://127.0.0.1:8000")
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
