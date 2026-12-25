"""Safe, reversible Windows desktop tools + Undo Ledger for TaskMitra JARVIS."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.parse
import uuid
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import psutil
import pyperclip
from PIL import ImageGrab

DATA_DIR = Path("/tmp/taskmitra_data") if os.getenv("VERCEL") else Path(__file__).parent / "data"
SANDBOX_DIR = DATA_DIR / "demo_downloads"
NOTES_DIR = DATA_DIR / "jarvis_notes"
TRASH_DIR = DATA_DIR / "jarvis_trash"
SCREENSHOT_PATH = DATA_DIR / "last_screen.png"
STATE_PATH = DATA_DIR / "jarvis_state.json"
_LOCK = threading.Lock()

HOME = Path.home()
ALLOWED_FOLDERS: Dict[str, Path] = {
    "sandbox": SANDBOX_DIR,
    "demo_downloads": SANDBOX_DIR,
    "demo": SANDBOX_DIR,
    "downloads": HOME / "Downloads",
    "desktop": HOME / "Desktop",
    "documents": HOME / "Documents",
    "notes": NOTES_DIR,
}

# Explicit allowlist prevents arbitrary command injection
APP_COMMANDS: Dict[str, List[str]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "files": ["explorer.exe"],
    "file explorer": ["explorer.exe"],
    "paint": ["mspaint.exe"],
    "mspaint": ["mspaint.exe"],
    "task manager": ["taskmgr.exe"],
    "settings": ["cmd", "/c", "start", "ms-settings:"],
    "vscode": ["cmd", "/c", "code"],
    "vs code": ["cmd", "/c", "code"],
    "code": ["cmd", "/c", "code"],
    "chrome": ["cmd", "/c", "start", "chrome"],
    "edge": ["cmd", "/c", "start", "msedge"],
    "terminal": ["cmd", "/c", "start", "wt"],
    "snipping tool": ["cmd", "/c", "start", "ms-screenclip:"],
}

CLOSE_ALLOWLIST: Dict[str, str] = {
    "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe",
    "calc": "CalculatorApp.exe",
    "paint": "mspaint.exe",
}

CATEGORY_MAP: Dict[str, str] = {
    ".pdf": "PDFs",
    ".png": "Images", ".jpg": "Images", ".jpeg": "Images", ".webp": "Images", ".gif": "Images",
    ".mp4": "Videos", ".mkv": "Videos", ".mov": "Videos", ".avi": "Videos",
    ".mp3": "Audio", ".wav": "Audio", ".m4a": "Audio", ".flac": "Audio",
    ".doc": "Docs", ".docx": "Docs", ".txt": "Docs", ".md": "Docs", ".pptx": "Docs", ".xlsx": "Docs", ".csv": "Docs",
    ".zip": "Archives", ".rar": "Archives", ".7z": "Archives", ".tar": "Archives",
    ".py": "Code", ".js": "Code", ".ts": "Code", ".html": "Code", ".css": "Code", ".json": "Code", ".java": "Code",
}

TOOL_SCHEMAS: List[Dict[str, str]] = [
    {"name": "system_status", "args": "{}", "risk_hint": "safe", "desc": "Get live CPU, RAM, battery, disk usage and top apps."},
    {"name": "open_app", "args": '{"app_name": "notepad|calculator|vscode|chrome|edge|explorer|settings|paint|task manager|terminal"}', "risk_hint": "safe", "desc": "Launch an allowlisted Windows application."},
    {"name": "open_url", "args": '{"url": "https://...", "label": "short name"}', "risk_hint": "safe", "desc": "Open an HTTP/HTTPS link in the default browser."},
    {"name": "web_search", "args": '{"query": "...", "site": "google|youtube|github|stackoverflow"}', "risk_hint": "safe", "desc": "Open a search query on Google, YouTube, GitHub, or StackOverflow."},
    {"name": "media_control", "args": '{"action": "mute|volume_up|volume_down|play_pause"}', "risk_hint": "safe", "desc": "Control Windows system audio volume or media playback."},
    {"name": "organize_folder", "args": '{"folder_name": "sandbox|downloads|desktop|documents"}', "risk_hint": "caution for personal folders, safe for sandbox", "desc": "Sort files in a folder into PDFs/Images/Docs/Code/Audio/Videos/Archives (fully undoable)."},
    {"name": "search_files", "args": '{"query": "filename text", "folder_name": "sandbox|downloads|desktop|documents|notes"}', "risk_hint": "safe", "desc": "Search files by name inside a folder."},
    {"name": "create_note", "args": '{"title": "...", "content": "...", "open_after": true|false}', "risk_hint": "safe", "desc": "Save a markdown/text note in jarvis_notes (reversible via Undo)."},
    {"name": "read_clipboard", "args": "{}", "risk_hint": "safe", "desc": "Read text currently copied in the Windows clipboard."},
    {"name": "write_clipboard", "args": '{"text": "..."}', "risk_hint": "safe", "desc": "Copy text to the Windows clipboard."},
    {"name": "screen_read", "args": '{"question": "what to inspect on screen"}', "risk_hint": "safe", "desc": "Capture a real screenshot of the laptop screen and OCR visible text with Sarvam Vision."},
    {"name": "focus_timer", "args": '{"minutes": 25, "label": "Study Session"}', "risk_hint": "safe", "desc": "Start a live focus timer in the JARVIS HUD."},
    {"name": "close_app", "args": '{"app_name": "notepad|calculator|paint"}', "risk_hint": "caution", "desc": "Close an allowlisted app (requires confirmation)."},
    {"name": "delete_file_guarded", "args": '{"filename": "old_report.txt", "folder_name": "sandbox|notes|downloads|desktop"}', "risk_hint": "dangerous", "desc": "Delete a file (ALWAYS blocked by Prism Safety Gate for approval; moves to trash so Undo still works)."},
    {"name": "undo_last_action", "args": "{}", "risk_hint": "safe", "desc": "Undo the most recent reversible file/note/delete action."},
    {"name": "create_audio_drama", "args": '{"source": "screen|clipboard|panchatantra|star_counter|one_percent|quiet_courage|custom text", "title": "...", "language_code": "te-IN|hi-IN|en-IN|ta-IN|kn-IN|mr-IN|bn-IN|gu-IN|pa-IN", "mode": "Audio Drama|Two-Host Podcast|Bedtime Story|Study Recap", "line_count": 5}', "risk_hint": "safe", "desc": "Launch Katha Studio to turn a starter book, your live laptop screen, clipboard, or custom chapter into a multi-voice Bulbul v4 Pro audio drama."},
]


def _ensure_dirs() -> None:
    for d in (DATA_DIR, SANDBOX_DIR, NOTES_DIR, TRASH_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _load_state_unlocked() -> Dict[str, Any]:
    _ensure_dirs()
    if not STATE_PATH.exists():
        data = {
            "dry_run": False,
            "undo_stack": [],
            "audit_log": [],
            "pending_approvals": [],
            "focus_timer": None,
            "last_screenshot_at": None,
        }
        STATE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {
            "dry_run": False,
            "undo_stack": [],
            "audit_log": [],
            "pending_approvals": [],
            "focus_timer": None,
            "last_screenshot_at": None,
        }


def _save_state_unlocked(data: Dict[str, Any]) -> None:
    _ensure_dirs()
    STATE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_state_snapshot() -> Dict[str, Any]:
    with _LOCK:
        st = _load_state_unlocked()
        return {
            "dry_run": bool(st.get("dry_run", False)),
            "undo_count": len(st.get("undo_stack", [])),
            "undo_top": st["undo_stack"][0]["label"] if st.get("undo_stack") else None,
            "audit_log": st.get("audit_log", [])[:20],
            "pending_approvals": st.get("pending_approvals", []),
            "focus_timer": st.get("focus_timer"),
            "last_screenshot_at": st.get("last_screenshot_at"),
            "sandbox_files": list_sandbox_files(),
        }


def set_dry_run(enabled: bool) -> Dict[str, Any]:
    with _LOCK:
        st = _load_state_unlocked()
        st["dry_run"] = bool(enabled)
        _save_state_unlocked(st)
    return get_state_snapshot()


def push_audit(entry: Dict[str, Any]) -> None:
    with _LOCK:
        st = _load_state_unlocked()
        st.setdefault("audit_log", []).insert(0, {
            **entry,
            "id": entry.get("id") or uuid.uuid4().hex[:8],
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        st["audit_log"] = st["audit_log"][:40]
        _save_state_unlocked(st)


def push_undo(label: str, ops: List[Dict[str, str]]) -> None:
    with _LOCK:
        st = _load_state_unlocked()
        st.setdefault("undo_stack", []).insert(0, {
            "id": uuid.uuid4().hex[:8],
            "label": label,
            "ops": ops,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        st["undo_stack"] = st["undo_stack"][:20]
        _save_state_unlocked(st)


def queue_approval(item: Dict[str, Any]) -> Dict[str, Any]:
    record = {
        "id": f"apr-{uuid.uuid4().hex[:8]}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        **item,
    }
    with _LOCK:
        st = _load_state_unlocked()
        st.setdefault("pending_approvals", []).insert(0, record)
        st["pending_approvals"] = st["pending_approvals"][:10]
        _save_state_unlocked(st)
    return record


def pop_approval(approval_id: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        st = _load_state_unlocked()
        items = st.get("pending_approvals", [])
        for i, it in enumerate(items):
            if it["id"] == approval_id:
                found = items.pop(i)
                _save_state_unlocked(st)
                return found
    return None


def list_sandbox_files() -> List[str]:
    _ensure_dirs()
    out: List[str] = []
    for p in sorted(SANDBOX_DIR.rglob("*")):
        if p.is_file():
            out.append(str(p.relative_to(SANDBOX_DIR)).replace("\\", "/"))
    return out[:40]


def seed_messy_sandbox() -> Dict[str, Any]:
    """Create sample messy files in data/demo_downloads so users can safely demo organize + undo."""
    _ensure_dirs()
    samples = {
        "AI_Exam_Notes.pdf": "%PDF-1.4\n% Sample study PDF placeholder\n",
        "vacation_photo.png": "PNG placeholder image",
        "project_pitch.docx": "Hackathon pitch draft",
        "old_report.txt": "Temporary draft report safe to test Prism delete guard.",
        "scraper.py": "print('hello jarvis')\n",
        "lecture_recording.mp3": "ID3 sample placeholder",
        "budget_2026.csv": "item,cost\ncoffee,120\nbooks,450\n",
    }
    created = []
    for name, content in samples.items():
        target = SANDBOX_DIR / name
        if not target.exists():
            target.write_text(content, encoding="utf-8")
            created.append(name)
    return {"created": created, "sandbox_files": list_sandbox_files()}


def get_system_telemetry() -> Dict[str, Any]:
    cpu = psutil.cpu_percent(interval=0.2)
    mem = psutil.virtual_memory()
    disk_root = "C:\\" if os.name == "nt" else ("/tmp" if os.getenv("VERCEL") else "/")
    disk = psutil.disk_usage(disk_root)
    try:
        battery = psutil.sensors_battery()
    except Exception:
        battery = None
    try:
        boot_hrs = round((time.time() - psutil.boot_time()) / 3600, 1)
    except Exception:
        boot_hrs = 0.0

    top_procs = []
    procs = []
    for p in psutil.process_iter(["name", "memory_percent"]):
        try:
            mp = p.info.get("memory_percent") or 0.0
            if mp > 0.3 and p.info.get("name"):
                procs.append((p.info["name"], round(mp, 1)))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    procs.sort(key=lambda x: -x[1])
    seen = set()
    for name, mp in procs:
        if name not in seen:
            seen.add(name)
            top_procs.append({"name": name, "ram_pct": mp})
        if len(top_procs) >= 5:
            break

    return {
        "cpu_pct": round(cpu, 1),
        "ram_pct": round(mem.percent, 1),
        "ram_used_gb": round((mem.total - mem.available) / (1024 ** 3), 1),
        "ram_total_gb": round(mem.total / (1024 ** 3), 1),
        "disk_pct": round(disk.percent, 1),
        "disk_free_gb": round(disk.free / (1024 ** 3), 1),
        "battery_pct": round(battery.percent, 0) if battery else None,
        "battery_charging": bool(battery.power_plugged) if battery else None,
        "uptime_hours": boot_hrs,
        "top_apps": top_procs,
    }


def _resolve_folder(folder_name: str) -> Path:
    key = (folder_name or "sandbox").strip().lower()
    if key in ALLOWED_FOLDERS:
        target = ALLOWED_FOLDERS[key]
        if target in (SANDBOX_DIR, NOTES_DIR):
            target.mkdir(parents=True, exist_ok=True)
        return target
    return SANDBOX_DIR


def _send_media_key(vk_code: int, presses: int = 1) -> None:
    # WScript.Shell sends standard Windows virtual media keys reliably without C++ deps
    key_map = {
        0xAD: "[char]173",  # Mute
        0xAE: "[char]174",  # Volume Down
        0xAF: "[char]175",  # Volume Up
        0xB3: "[char]179",  # Play/Pause
    }
    char_expr = key_map.get(vk_code)
    if not char_expr:
        return
    ps = f"$w = New-Object -ComObject WScript.Shell; 1..{presses} | ForEach-Object {{ $w.SendKeys({char_expr}) }}"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, timeout=8)


def execute_tool(
    name: str,
    args: Dict[str, Any],
    *,
    dry_run: bool = False,
    vision_fn: Optional[Callable[[bytes, str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Execute one structured OS tool safely. Never runs arbitrary shell commands."""
    _ensure_dirs()
    tool = (name or "").strip().lower()
    args = args or {}

    if tool == "system_status":
        data = get_system_telemetry()
        bat = f", battery {int(data['battery_pct'])}% ({'charging' if data['battery_charging'] else 'on battery'})" if data["battery_pct"] is not None else ""
        return {
            "ok": True,
            "summary": f"CPU {data['cpu_pct']}%, RAM {data['ram_pct']}% ({data['ram_used_gb']}/{data['ram_total_gb']} GB), Disk {data['disk_pct']}% used{bat}.",
            "data": data,
            "reversible": False,
        }

    if tool == "open_app":
        raw_app = str(args.get("app_name", "")).strip().lower()
        cmd = APP_COMMANDS.get(raw_app)
        if not cmd:
            for k, v in APP_COMMANDS.items():
                if k in raw_app or raw_app in k:
                    raw_app, cmd = k, v
                    break
        if not cmd:
            return {"ok": False, "summary": f"App '{raw_app}' is not in the safe allowlist."}
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would launch {raw_app.title()}."}
        if os.getenv("VERCEL") or os.name != "nt":
            return {"ok": True, "summary": f"Cloud mode: '{raw_app.title()}' launch runs on your local Windows PC (try Katha Studio, Prism Safety Gate, or Sandbox here!)."}
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False)
        return {"ok": True, "summary": f"Launched {raw_app.title()}."}

    if tool == "open_url":
        url = str(args.get("url", "")).strip()
        label = str(args.get("label") or url).strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            return {"ok": False, "summary": "Blocked non-HTTP(S) URL for safety."}
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would open {label} ({url})."}
        if os.getenv("VERCEL"):
            return {"ok": True, "summary": f"Cloud mode ready link: {label} ({url})", "data": {"url": url}}
        webbrowser.open(url)
        return {"ok": True, "summary": f"Opened {label} in your browser."}

    if tool == "web_search":
        q = str(args.get("query", "")).strip()
        site = str(args.get("site", "google")).strip().lower()
        if not q:
            return {"ok": False, "summary": "Missing search query."}
        enc = urllib.parse.quote_plus(q)
        url_map = {
            "youtube": f"https://www.youtube.com/results?search_query={enc}",
            "github": f"https://github.com/search?q={enc}",
            "stackoverflow": f"https://stackoverflow.com/search?q={enc}",
            "google": f"https://www.google.com/search?q={enc}",
        }
        url = url_map.get(site, url_map["google"])
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would search {site.title()} for '{q}'."}
        if os.getenv("VERCEL"):
            return {"ok": True, "summary": f"Cloud mode search link: {site.title()} — '{q}' ({url})", "data": {"url": url}}
        webbrowser.open(url)
        return {"ok": True, "summary": f"Searched {site.title()} for '{q}'."}

    if tool == "media_control":
        action = str(args.get("action", "mute")).strip().lower()
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would run media action: {action}."}
        if os.name != "nt":
            return {"ok": False, "summary": "Media key control requires Windows."}
        if action == "mute":
            _send_media_key(0xAD, 1)
        elif action == "volume_up":
            _send_media_key(0xAF, 5)
        elif action == "volume_down":
            _send_media_key(0xAE, 5)
        elif action == "play_pause":
            _send_media_key(0xB3, 1)
        else:
            return {"ok": False, "summary": f"Unknown media action '{action}'."}
        return {"ok": True, "summary": f"Executed Windows media control: {action}."}

    if tool == "organize_folder":
        folder_name = str(args.get("folder_name", "sandbox")).strip().lower()
        folder = _resolve_folder(folder_name)
        if not folder.exists():
            return {"ok": False, "summary": f"Folder '{folder}' does not exist."}
        if folder == SANDBOX_DIR and not any(p.is_file() for p in folder.iterdir()):
            seed_messy_sandbox()
        ops: List[Dict[str, str]] = []
        moved = []
        for item in sorted(folder.iterdir()):
            if not item.is_file() or item.name.startswith("."):
                continue
            cat = CATEGORY_MAP.get(item.suffix.lower(), "Others")
            dest_dir = folder / cat
            dest = dest_dir / item.name
            if dry_run:
                moved.append(f"{item.name} → {cat}/")
                continue
            dest_dir.mkdir(exist_ok=True)
            counter = 1
            while dest.exists():
                dest = dest_dir / f"{item.stem}_{counter}{item.suffix}"
                counter += 1
            shutil.move(str(item), str(dest))
            ops.append({"type": "move", "src": str(item), "dst": str(dest)})
            moved.append(f"{item.name} → {cat}/")
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would organize {len(moved)} file(s) in {folder.name}: {', '.join(moved[:6])}."}
        if ops:
            push_undo(f"Organized {len(ops)} file(s) in {folder.name}", ops)
        return {
            "ok": True,
            "summary": f"Organized {len(ops)} file(s) in {folder.name} ({', '.join(moved[:6])}). Reversible with Undo!" if ops else f"No loose files to organize in {folder.name}.",
            "data": {"moved": moved, "folder": str(folder)},
            "reversible": bool(ops),
        }

    if tool == "search_files":
        query = str(args.get("query", "")).strip().lower()
        folder = _resolve_folder(str(args.get("folder_name", "sandbox")))
        if not folder.exists():
            return {"ok": False, "summary": f"Folder '{folder}' not found."}
        matches = []
        for p in folder.rglob("*"):
            if p.is_file() and (not query or query in p.name.lower()):
                matches.append(str(p.relative_to(folder)).replace("\\", "/"))
            if len(matches) >= 15:
                break
        return {
            "ok": True,
            "summary": f"Found {len(matches)} file(s) in {folder.name}: {', '.join(matches[:6])}" if matches else f"No files matching '{query}' in {folder.name}.",
            "data": {"matches": matches, "folder": str(folder)},
        }

    if tool == "create_note":
        title = str(args.get("title", "jarvis_note")).strip() or "jarvis_note"
        content = str(args.get("content", "")).strip()
        open_after = bool(args.get("open_after", False))
        safe_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in title)[:40] or "note"
        path = NOTES_DIR / f"{safe_slug}_{uuid.uuid4().hex[:4]}.txt"
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would create note '{path.name}'."}
        path.write_text(f"# {title}\n\n{content}\n", encoding="utf-8")
        push_undo(f"Created note {path.name}", [{"type": "delete_created", "path": str(path)}])
        if open_after and os.name == "nt":
            subprocess.Popen(["notepad.exe", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {
            "ok": True,
            "summary": f"Saved note '{path.name}' in jarvis_notes." + (" Opened in Notepad." if open_after else ""),
            "data": {"path": str(path), "filename": path.name},
            "reversible": True,
        }

    if tool == "read_clipboard":
        if os.getenv("VERCEL"):
            return {"ok": False, "summary": "Clipboard reading runs in local Windows mode."}
        try:
            clip = pyperclip.paste() or ""
        except Exception as exc:
            return {"ok": False, "summary": f"Clipboard unavailable: {exc}"}
        preview = clip.strip()[:160]
        return {
            "ok": True,
            "summary": f"Clipboard ({len(clip)} chars): {preview}" if clip.strip() else "Clipboard is currently empty.",
            "data": {"text": clip[:3000]},
        }

    if tool == "write_clipboard":
        text = str(args.get("text", ""))
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would copy {len(text)} chars to clipboard."}
        if os.getenv("VERCEL"):
            return {"ok": True, "summary": f"Cloud mode: prepared {len(text)} chars (copy runs in local Windows mode)."}
        pyperclip.copy(text)
        return {"ok": True, "summary": f"Copied {len(text)} chars to your Windows clipboard."}

    if tool == "screen_read":
        question = str(args.get("question", "Summarize visible screen text")).strip()
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would capture screenshot & analyze with Sarvam Vision for: {question}."}
        if os.getenv("VERCEL") or os.name != "nt":
            return {"ok": False, "summary": "Desktop screen capture runs in local Windows mode — upload any PDF or photo inside Katha Studio's Scan tab here!"}
        try:
            img = ImageGrab.grab()
            img.thumbnail((1600, 1000))
            img.save(SCREENSHOT_PATH, format="PNG")
            img_bytes = SCREENSHOT_PATH.read_bytes()
        except Exception as exc:
            return {"ok": False, "summary": f"Screenshot failed: {exc}"}
        with _LOCK:
            st = _load_state_unlocked()
            st["last_screenshot_at"] = datetime.now(timezone.utc).isoformat()
            _save_state_unlocked(st)
        ocr_text = ""
        if vision_fn:
            try:
                vis = vision_fn(img_bytes, "screen.png")
                ocr_text = vis.get("text", "")
            except Exception as exc:
                ocr_text = f"(Vision OCR note: {str(exc)[:120]})"
        return {
            "ok": True,
            "summary": f"Captured desktop screenshot ({img.size[0]}x{img.size[1]})." + (f" Vision read {len(ocr_text)} chars." if ocr_text else ""),
            "data": {"screenshot_url": f"/api/screen/latest?t={int(time.time())}", "ocr_text": ocr_text[:2500]},
        }

    if tool == "focus_timer":
        mins = max(1, min(180, int(args.get("minutes", 25) or 25)))
        label = str(args.get("label", "Deep Focus")).strip() or "Deep Focus"
        ends_at = (time.time() + mins * 60) * 1000
        timer = {"label": label, "minutes": mins, "ends_at_ms": ends_at}
        with _LOCK:
            st = _load_state_unlocked()
            st["focus_timer"] = timer
            _save_state_unlocked(st)
        return {"ok": True, "summary": f"Started {mins}-minute focus timer: {label}.", "data": timer}

    if tool == "close_app":
        raw_app = str(args.get("app_name", "")).strip().lower()
        exe = CLOSE_ALLOWLIST.get(raw_app)
        if not exe:
            return {"ok": False, "summary": f"Refused to close '{raw_app}' (not in safe close allowlist)."}
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would close {exe}."}
        if os.getenv("VERCEL") or os.name != "nt":
            return {"ok": False, "summary": "App closing runs in local Windows mode."}
        res = subprocess.run(["taskkill", "/IM", exe], capture_output=True, text=True, check=False)
        return {"ok": res.returncode == 0, "summary": f"Requested close for {exe}." if res.returncode == 0 else f"{exe} was not running."}

    if tool == "delete_file_guarded":
        fname = Path(str(args.get("filename", "")).strip()).name
        folder = _resolve_folder(str(args.get("folder_name", "sandbox")))
        if not fname:
            return {"ok": False, "summary": "No filename specified."}
        target = folder / fname
        if not target.exists():
            return {"ok": False, "summary": f"File '{fname}' not found in {folder.name}."}
        if dry_run:
            return {"ok": True, "summary": f"[Dry Run] Would move '{fname}' from {folder.name} to safe trash."}
        trash_dst = TRASH_DIR / f"{uuid.uuid4().hex[:6]}_{fname}"
        shutil.move(str(target), str(trash_dst))
        push_undo(f"Trashed {fname} from {folder.name}", [{"type": "move", "src": str(target), "dst": str(trash_dst)}])
        return {
            "ok": True,
            "summary": f"Safely moved '{fname}' to jarvis_trash (reversible via Undo).",
            "data": {"trashed_from": str(target), "trash_path": str(trash_dst)},
            "reversible": True,
        }

    if tool == "undo_last_action":
        return undo_last_action()

    return {"ok": False, "summary": f"Unknown tool '{tool}'."}


def undo_last_action() -> Dict[str, Any]:
    with _LOCK:
        st = _load_state_unlocked()
        stack = st.get("undo_stack", [])
        if not stack:
            return {"ok": False, "summary": "Nothing left to undo."}
        entry = stack.pop(0)
        _save_state_unlocked(st)

    restored = 0
    touched_dirs = set()
    for op in reversed(entry.get("ops", [])):
        if op.get("type") == "move":
            src = Path(op["src"])
            dst = Path(op["dst"])
            if dst.exists():
                touched_dirs.add(dst.parent)
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst), str(src))
                restored += 1
        elif op.get("type") == "delete_created":
            p = Path(op["path"])
            if p.exists():
                p.unlink()
                restored += 1
    for d in touched_dirs:
        try:
            if d.exists() and d.is_dir() and d.name in set(CATEGORY_MAP.values()) | {"Others"} and not any(d.iterdir()):
                d.rmdir()
        except OSError:
            pass
    return {
        "ok": True,
        "summary": f"Undid '{entry['label']}' ({restored} item(s) restored).",
        "data": {"undone": entry["label"], "restored": restored},
    }
