"""Internal 24-hour automated health & integrity audit for TaskMitra Studio."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil

import audio_master

DATA_DIR = Path("/tmp/taskmitra_data") if os.getenv("VERCEL") else Path(__file__).parent / "data"
STATIC_DIR = Path(__file__).parent / "static"
AUDIT_PATH = DATA_DIR / "audit_history.json"
INTERVAL_SECONDS = 24 * 60 * 60  # Every 24 hours

_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_SCHEDULER_STARTED = False
_NEXT_RUN_ISO: Optional[str] = None


def _load_history_unlocked() -> List[Dict[str, Any]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not AUDIT_PATH.exists():
        return []
    try:
        raw = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else []
    except json.JSONDecodeError:
        return []


def _save_history_unlocked(entries: List[Dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_PATH.write_text(json.dumps(entries[:30], ensure_ascii=False, indent=2), encoding="utf-8")


def run_audit(trigger: str = "manual") -> Dict[str, Any]:
    """Run all internal integrity checks without burning paid Sarvam API credits."""
    t0 = time.perf_counter()
    checks: List[Dict[str, Any]] = []

    # 1. Sarvam API key configured (never reveals or logs the secret)
    key_ok = bool(os.getenv("SARVAM_API_KEY", "").strip())
    checks.append({
        "name": "sarvam_api_key",
        "status": "pass" if key_ok else "fail",
        "detail": "SARVAM_API_KEY configured in environment (Sarvam-only)" if key_ok else "SARVAM_API_KEY missing in environment",
    })

    # 2. Static UI files intact
    missing_assets = [
        fn for fn in ("index.html", "styles.css", "app.js")
        if not (STATIC_DIR / fn).exists() or (STATIC_DIR / fn).stat().st_size < 100
    ]
    checks.append({
        "name": "static_assets",
        "status": "pass" if not missing_assets else "fail",
        "detail": "All 3 UI assets intact" if not missing_assets else f"Missing/empty: {', '.join(missing_assets)}",
    })

    # 3. Katha library JSON integrity (ensure featured cold-start seed runs before auditing)
    lib_path = DATA_DIR / "kathaverse_library.json"
    if not lib_path.exists():
        try:
            import library_store
            library_store.get_library_snapshot()
        except Exception:
            pass
    lib_data: Dict[str, Any] = {}
    if lib_path.exists():
        try:
            lib_data = json.loads(lib_path.read_text(encoding="utf-8"))
            checks.append({
                "name": "library_json",
                "status": "pass",
                "detail": f"{len(lib_data.get('episodes', []))} episode(s) parsed cleanly",
            })
        except Exception as exc:
            checks.append({
                "name": "library_json",
                "status": "fail",
                "detail": f"Corrupt JSON: {str(exc)[:100]}",
            })
    else:
        checks.append({
            "name": "library_json",
            "status": "warn",
            "detail": "Library file not initialized yet",
        })

    # 4. Audio file integrity across all saved episodes
    broken_audio: List[str] = []
    verified_clips = 0
    for ep in lib_data.get("episodes", []):
        eid = ep.get("id", "unknown")
        ep_dir = DATA_DIR / "episodes" / eid
        full_mp3 = ep_dir / "full_episode.mp3"
        if ep.get("has_full_audio") and (not full_mp3.exists() or full_mp3.stat().st_size < 1024):
            broken_audio.append(f"{eid}/full_episode.mp3")
        elif full_mp3.exists():
            verified_clips += 1
        for ln in ep.get("lines", []):
            if ln.get("has_audio"):
                lp = ep_dir / f"line_{ln['index']}.mp3"
                if not lp.exists() or lp.stat().st_size < 1024:
                    broken_audio.append(f"{eid}/line_{ln['index']}.mp3")
                else:
                    verified_clips += 1
    checks.append({
        "name": "episode_audio_files",
        "status": "pass" if not broken_audio else "fail",
        "detail": f"Verified {verified_clips} playable MP3 file(s)" if not broken_audio else f"Missing/tiny: {', '.join(broken_audio[:5])}",
    })

    # 5. JARVIS state & sandbox integrity
    jarvis_path = DATA_DIR / "jarvis_state.json"
    if jarvis_path.exists():
        try:
            jst = json.loads(jarvis_path.read_text(encoding="utf-8"))
            checks.append({
                "name": "jarvis_state",
                "status": "pass",
                "detail": f"Valid state ({len(jst.get('audit_log', []))} audit events, {len(jst.get('undo_stack', []))} undo items)",
            })
        except Exception as exc:
            checks.append({
                "name": "jarvis_state",
                "status": "fail",
                "detail": f"Corrupt state JSON: {str(exc)[:100]}",
            })
    else:
        checks.append({
            "name": "jarvis_state",
            "status": "pass",
            "detail": "Ready (clean default state)",
        })

    # 6. Cinema gapless mastering & timestamp integrity check
    ffmpeg_ok = audio_master.is_available()
    ep_list = lib_data.get("episodes", [])
    gapless_count = sum(
        1 for ep in ep_list
        if ep.get("mastering", {}).get("mode") == "cinema-gapless"
        and all("start_sec" in ln for ln in ep.get("lines", []))
    )
    checks.append({
        "name": "gapless_audio_master",
        "status": "pass" if (ffmpeg_ok and gapless_count == len(ep_list)) else "warn",
        "detail": (
            f"ffmpeg ready · {gapless_count}/{len(ep_list)} episode(s) mastered gapless"
            if ffmpeg_ok else "ffmpeg missing — fallback concat active"
        ),
    })

    # 7. Disk headroom check (Vercel ephemeral /tmp typically provides ~0.2-0.5 GB free)
    is_vercel = bool(os.getenv("VERCEL"))
    disk_root = "C:\\" if os.name == "nt" else ("/tmp" if is_vercel else "/")
    free_gb = round(psutil.disk_usage(disk_root).free / (1024 ** 3), 2)
    min_gb = 0.05 if is_vercel else 1.0
    checks.append({
        "name": "disk_space",
        "status": "pass" if free_gb >= min_gb else "warn",
        "detail": f"{free_gb} GB free ({'serverless /tmp' if is_vercel else 'local disk'})",
    })

    overall = (
        "fail" if any(c["status"] == "fail" for c in checks)
        else "warn" if any(c["status"] == "warn" for c in checks)
        else "pass"
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    report = {
        "id": f"aud-{uuid.uuid4().hex[:8]}",
        "trigger": trigger,
        "overall": overall,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "duration_ms": elapsed_ms,
        "checks": checks,
    }

    with _LOCK:
        hist = _load_history_unlocked()
        hist.insert(0, report)
        _save_history_unlocked(hist)

    return report


def get_audit_status() -> Dict[str, Any]:
    with _LOCK:
        hist = _load_history_unlocked()
    if not hist and os.getenv("VERCEL"):
        try:
            hist = [run_audit(trigger="serverless_init")]
        except Exception:
            pass
    return {
        "interval_hours": 24,
        "scheduler_active": _SCHEDULER_STARTED,
        "next_run_at": _NEXT_RUN_ISO,
        "total_runs": len(hist),
        "latest": hist[0] if hist else None,
        "history": hist[:10],
    }


def _scheduler_loop() -> None:
    global _NEXT_RUN_ISO
    # Initial startup audit runs immediately
    try:
        run_audit(trigger="startup")
    except Exception:
        pass
    while not _STOP_EVENT.is_set():
        nxt = datetime.now(timezone.utc) + timedelta(seconds=INTERVAL_SECONDS)
        _NEXT_RUN_ISO = nxt.isoformat()
        if _STOP_EVENT.wait(timeout=INTERVAL_SECONDS):
            break
        try:
            run_audit(trigger="scheduled_24h")
        except Exception:
            pass


def start_scheduler() -> None:
    global _SCHEDULER_STARTED
    if os.getenv("VERCEL"):
        return
    if _SCHEDULER_STARTED:
        return
    _SCHEDULER_STARTED = True
    _STOP_EVENT.clear()
    t = threading.Thread(target=_scheduler_loop, daemon=True, name="internal-audit-24h")
    t.start()
