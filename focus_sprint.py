"""Resolution 05: Stop Procrastinating — Focus Sprint Execution Coach.

Powered exclusively by SARVAM_API_KEY:
- sarvam-prism   : Classifies procrastination friction (overwhelm, distraction, perfectionism, boredom, fatigue)
- sarvam-105b    : Breaks goals into a 2-minute anti-paralysis starter + timed realistic sprint plan & dynamic replanning
- bulbul:v4-flash: Synthesizes warm, zero-guilt spoken motivational check-ins across 10 Indian languages + English
"""

from __future__ import annotations

import base64
from typing import Any, Dict, List

import katha_service
import library_store


def _score_friction(goal: str) -> Dict[str, Any]:
    client = katha_service.get_client()
    try:
        res = client.decisions.create(
            model="sarvam-prism",
            state={"goal": goal[:800]},
            questions={
                "friction_type": {
                    "type": "choice",
                    "instructions": "Which procrastination barrier most likely stalls someone facing this goal?",
                    "criteria": {
                        "overwhelm": "Too many chapters, steps, or tasks at once making it hard to start",
                        "boring_material": "Dry, repetitive, or dense reading that drains motivation",
                        "distraction": "Scattered focus, phone/messages, or unclear environment",
                        "perfectionism": "Fear of doing it imperfectly causing hesitation or delay",
                        "fatigue": "Low energy, tiredness, or tight late-night deadline stress",
                    },
                },
                "procrastination_risk": {
                    "type": "noul",
                    "instructions": "How likely is a student or builder to procrastinate on starting this task without a plan?",
                },
            },
        )
        ans = getattr(res, "answers", None) or {}
        ft_obj = ans.get("friction_type")
        ft = getattr(ft_obj, "choice", None) or "overwhelm"
        probs = getattr(ft_obj, "probabilities", None) or {}
        risk_val = float(getattr(ans.get("procrastination_risk"), "noul", 0.62) or 0.62)
        return {
            "enabled": True,
            "friction_type": str(ft),
            "friction_label": str(ft).replace("_", " ").title(),
            "risk_pct": max(15, min(98, int(round(risk_val * 100)))),
            "probabilities": {str(k): round(float(v), 2) for k, v in dict(probs).items()},
        }
    except Exception:
        return {
            "enabled": False,
            "friction_type": "overwhelm",
            "friction_label": "Overwhelm",
            "risk_pct": 65,
            "probabilities": {},
        }


def _speak_coach(text: str, language_code: str) -> Dict[str, Any]:
    lang = language_code if language_code in library_store.VOICE_CASTS else "en-IN"
    cast = library_store.VOICE_CASTS[lang]["cast"]
    speaker = cast[0]["speaker"]
    try:
        audio = katha_service.synthesize_line(
            text=katha_service.strip_tts_tags(text)[:450],
            language_code=lang,
            speaker=speaker,
            tts_model="bulbul:v4-flash",
            pace=1.00,
            pitch=0.00,
            loudness=1.00,
            speech_sample_rate=48000,
            temperature=0.55,
        )
        return {
            "audio_base64": base64.b64encode(audio["mp3_bytes"]).decode("ascii"),
            "mime_type": "audio/mp3",
            "speaker": speaker,
        }
    except Exception:
        return {"audio_base64": "", "mime_type": "audio/mp3", "speaker": speaker}


def _fit_sprints_to_budget(sprints: List[Dict[str, Any]], budget: int) -> List[Dict[str, Any]]:
    """Mathematically guarantee sprint durations + breaks never exceed the user's time budget."""
    if not sprints or budget <= 0:
        return sprints
    total_now = sum(s["minutes"] + s["break_after_min"] for s in sprints)
    if total_now <= budget:
        return sprints
    scale = budget / float(total_now)
    for s in sprints:
        s["break_after_min"] = max(0, min(5, int(round(s["break_after_min"] * scale))))
        s["minutes"] = max(5, int(round(s["minutes"] * scale)))
    while sum(s["minutes"] + s["break_after_min"] for s in sprints) > budget:
        changed = False
        for s in reversed(sprints):
            if s["break_after_min"] > 0:
                s["break_after_min"] -= 1
                changed = True
                break
        if not changed:
            for s in reversed(sprints):
                if s["minutes"] > 5:
                    s["minutes"] -= 1
                    changed = True
                    break
        if not changed:
            break
    return sprints


def _is_latin_english(text: str) -> bool:
    if not text:
        return False
    non_ascii_letters = sum(1 for ch in text if ord(ch) > 127 and ch.isalpha())
    return non_ascii_letters == 0


def _coach_lang_instruction(lang: str, lang_name: str) -> str:
    if lang == "en-IN":
        return "Write `coach_script_native` in warm, clear Indian English (ASCII/Latin script ONLY — zero Hindi, Marathi, or other scripts)."
    return f"Write `coach_script_native` in warm spoken {lang_name} native script (2 encouraging sentences, zero guilt, ready to speak aloud)."


def _normalize_coach_script(lang: str, native: str, english: str, fallback: str) -> str:
    clean_en = (english or fallback).strip()
    clean_nat = (native or clean_en).strip()
    if lang == "en-IN" and not _is_latin_english(clean_nat):
        return clean_en
    return clean_nat


def plan_focus_sprint(
    *,
    goal: str,
    hours_available: float = 2.0,
    language_code: str = "en-IN",
    model: str = "sarvam-105b",
) -> Dict[str, Any]:
    clean_goal = (goal or "").strip()
    if len(clean_goal) < 3:
        raise ValueError("Tell TaskMitra what you want to finish (at least a few words).")
    hours = max(0.5, min(12.0, float(hours_available or 2.0)))
    total_mins = int(round(hours * 60))
    lang = language_code if language_code in library_store.VOICE_CASTS else "en-IN"
    lang_name = library_store.VOICE_CASTS[lang]["name"]
    allowed_models = {"sarvam-105b", "gemma4", "qwen38-27b", "deepseekv4.1-flash-1214"}
    chosen_model = model if model in allowed_models else "sarvam-105b"

    friction = _score_friction(clean_goal)
    client = katha_service.get_client()

    prompt = (
        f"You are TaskMitra, a warm, loving, anti-procrastination execution coach.\n"
        f"Goal: \"{clean_goal}\"\n"
        f"Total time available: {total_mins} minutes ({hours}h).\n"
        f"Detected barrier (Sarvam Prism): {friction['friction_label']} ({friction['risk_pct']}% risk).\n"
        f"Create a realistic, motivating plan with 4 to 6 focused sprints that fit cleanly inside {total_mins} minutes (including short breaks).\n"
        f"Write titles/tips in crisp English. {_coach_lang_instruction(lang, lang_name)}\n"
        f"IMPORTANT: Keep break_after_min between 2 and 5 minutes so sum(minutes + break_after_min) <= {total_mins}.\n"
        'Return STRICT JSON only: {"plan_title": string, "two_minute_starter": string, '
        '"sprints": [{"title": string, "minutes": int, "break_after_min": int, "micro_tip": string, "katha_recap_prompt": string}], '
        '"coach_script_native": string, "coach_script_english": string}'
    )
    kwargs: Dict[str, Any] = dict(
        model=chosen_model,
        messages=[
            {"role": "system", "content": "Return valid JSON only. No markdown fences."},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        max_tokens=900,
    )
    if chosen_model != "gemma4":
        kwargs["reasoning_effort"] = "none"

    res = client.chat.completions_v2(**kwargs)
    parsed = katha_service._strip_json(res.choices[0].message.content or "")

    sprints: List[Dict[str, Any]] = []
    for idx, item in enumerate((parsed.get("sprints") or [])[:7]):
        if not isinstance(item, dict) or not item.get("title"):
            continue
        mins = max(5, min(60, int(item.get("minutes") or 20)))
        brk = max(0, min(15, int(item.get("break_after_min") or 5)))
        sprints.append({
            "index": idx,
            "title": str(item["title"]).strip()[:100],
            "minutes": mins,
            "break_after_min": brk,
            "micro_tip": str(item.get("micro_tip") or "Silence notifications and focus on one step.").strip()[:180],
            "katha_recap_prompt": str(item.get("katha_recap_prompt") or item["title"]).strip()[:240],
            "done": False,
        })
    if not sprints:
        raise RuntimeError("Could not generate a sprint plan — please try again.")

    sprints = _fit_sprints_to_budget(sprints, total_mins)
    coach_en = str(parsed.get("coach_script_english") or "You got this! Start with just two calm minutes.").strip()
    coach_native = _normalize_coach_script(lang, str(parsed.get("coach_script_native") or ""), coach_en, "You got this! Start with just two calm minutes.")
    audio = _speak_coach(coach_native, lang)

    return {
        "plan_title": str(parsed.get("plan_title") or clean_goal[:60]).strip(),
        "goal": clean_goal,
        "hours_available": hours,
        "total_planned_min": sum(s["minutes"] + s["break_after_min"] for s in sprints),
        "language_code": lang,
        "language_name": lang_name,
        "model_used": chosen_model,
        "two_minute_starter": str(parsed.get("two_minute_starter") or "Open your notes and write the very first bullet.").strip()[:220],
        "sprints": sprints,
        "friction": friction,
        "coach_script_native": coach_native,
        "coach_script_english": coach_en,
        "coach_audio": audio,
        "models_used": ["sarvam-prism", chosen_model, "bulbul:v4-flash"],
    }


def replan_focus_sprint(
    *,
    goal: str,
    remaining_sprints: List[Dict[str, Any]],
    minutes_left: int = 45,
    language_code: str = "en-IN",
    reason: str = "fell behind",
) -> Dict[str, Any]:
    pending = [s for s in (remaining_sprints or []) if not s.get("done")]
    if not pending:
        return {
            "sprints": [],
            "two_minute_starter": "Everything is already done — take a well-earned break!",
            "coach_script_native": "Amazing work, every single sprint is complete!",
            "coach_script_english": "Amazing work, every single sprint is complete!",
            "coach_audio": _speak_coach("Amazing work, every single sprint is complete!", language_code),
            "models_used": ["bulbul:v4-flash"],
        }
    budget = max(15, min(360, int(minutes_left or 45)))
    lang = language_code if language_code in library_store.VOICE_CASTS else "en-IN"
    lang_name = library_store.VOICE_CASTS[lang]["name"]
    client = katha_service.get_client()

    titles_txt = "\n".join(f"- {s.get('title', 'Task')} (was {s.get('minutes', 20)}m)" for s in pending)
    prompt = (
        f"You are TaskMitra, a kind zero-guilt coach adjusting a schedule after the user '{reason}'.\n"
        f"Goal: \"{goal}\"\n"
        f"Remaining tasks:\n{titles_txt}\n"
        f"New time budget: {budget} minutes total.\n"
        f"Re-prioritize and compress into 2 to 5 realistic high-impact sprints fitting inside {budget} minutes. Never scold the user!\n"
        f"{_coach_lang_instruction(lang, lang_name)}\n"
        f"IMPORTANT: Keep break_after_min between 0 and 5 minutes so sum(minutes + break_after_min) <= {budget}.\n"
        'Return STRICT JSON only: {"two_minute_starter": string, '
        '"sprints": [{"title": string, "minutes": int, "break_after_min": int, "micro_tip": string, "katha_recap_prompt": string}], '
        '"coach_script_native": string, "coach_script_english": string}'
    )
    res = client.chat.completions_v2(
        model="sarvam-105b",
        messages=[
            {"role": "system", "content": "Return valid JSON only. No markdown fences."},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        reasoning_effort="none",
        max_tokens=800,
    )
    parsed = katha_service._strip_json(res.choices[0].message.content or "")
    new_sprints: List[Dict[str, Any]] = []
    for idx, item in enumerate((parsed.get("sprints") or [])[:6]):
        if not isinstance(item, dict) or not item.get("title"):
            continue
        new_sprints.append({
            "index": idx,
            "title": str(item["title"]).strip()[:100],
            "minutes": max(5, min(45, int(item.get("minutes") or 12))),
            "break_after_min": max(0, min(10, int(item.get("break_after_min") or 3))),
            "micro_tip": str(item.get("micro_tip") or "Focus on the core 20% that unlocks 80% of results.").strip()[:180],
            "katha_recap_prompt": str(item.get("katha_recap_prompt") or item["title"]).strip()[:240],
            "done": False,
        })
    if not new_sprints:
        per = max(5, budget // len(pending))
        new_sprints = [{**s, "index": i, "minutes": per, "break_after_min": 2, "done": False} for i, s in enumerate(pending)]

    new_sprints = _fit_sprints_to_budget(new_sprints, budget)
    coach_en = str(parsed.get("coach_script_english") or "No worries at all — let us take the fresh short plan one calm step at a time.").strip()
    coach_native = _normalize_coach_script(lang, str(parsed.get("coach_script_native") or ""), coach_en, "No worries at all — let us take the fresh short plan one calm step at a time.")
    return {
        "two_minute_starter": str(parsed.get("two_minute_starter") or "Take one deep breath and start Sprint 1 now.").strip()[:220],
        "sprints": new_sprints,
        "total_planned_min": sum(s["minutes"] + s["break_after_min"] for s in new_sprints),
        "coach_script_native": coach_native,
        "coach_script_english": coach_en,
        "coach_audio": _speak_coach(coach_native, lang),
        "models_used": ["sarvam-105b", "bulbul:v4-flash"],
    }
