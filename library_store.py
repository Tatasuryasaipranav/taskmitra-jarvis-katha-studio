"""Local persistence for Katha Studio starter books, progressive multi-act episodes & streaks."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_DIR = Path("/tmp/taskmitra_data") if os.getenv("VERCEL") else Path(__file__).parent / "data"
EPISODES_DIR = DATA_DIR / "episodes"
STORE_PATH = DATA_DIR / "kathaverse_library.json"
_LOCK = threading.Lock()
_SAFE_EP_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")


def _safe_episode_dir(episode_id: str) -> Optional[Path]:
    """Validate episode_id against strict allowlist and enforce containment under EPISODES_DIR."""
    eid = str(episode_id or "").strip()
    if not _SAFE_EP_ID_RE.fullmatch(eid):
        return None
    root = EPISODES_DIR.resolve()
    target = (EPISODES_DIR / eid).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target

# Natural & sweet 100%-native voice archetypes (48 kHz, temperature=0.55, natural pace=0.98-1.00, loudness=1.00).
# Every story dynamically selects 3 distinct voices matched to its concept with ZERO cross-lingual accent drift.
VOICE_ARCHETYPES: Dict[str, Dict[str, Dict[str, Any]]] = {
    "te-IN": {
        "mother":      {"label": "Mother / Amma",     "speaker": "sravani_te_companion",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Natural, loving, sweet Telugu Amma"},
        "grandmother": {"label": "Grandmother",       "speaker": "mounika_te_narration",    "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Soft, soothing native Bamma storyteller"},
        "grandfather": {"label": "Grandfather",       "speaker": "chiranjeevi_te_stories",  "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm, classic native Thatha storyteller"},
        "father":      {"label": "Father / Nanna",    "speaker": "charan_te_companion",     "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind, natural, warm Nanna"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "bindu_te_customer",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Sweet, clear, natural young Telugu voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "lavanya_te_narration",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Gentle, smiling native Telugu girl voice"},
        "brother":     {"label": "Brother",           "speaker": "venkat_te_narration",     "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Smooth, friendly big brother"},
        "friend":      {"label": "Friend / Character","speaker": "pooja_te_conversation",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Warm, cheerful talking friend"},
    },
    "hi-IN": {
        "mother":      {"label": "Mother / Maa",      "speaker": "roopa_hi_companion",      "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Natural, warm Indian Maa"},
        "grandmother": {"label": "Grandmother / Dadi","speaker": "suman_hi_companion",      "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Soft, loving Dadi storyteller"},
        "grandfather": {"label": "Grandfather / Dada","speaker": "ratan_hi_latenight_warm", "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Cozy, gentle Dada voice"},
        "father":      {"label": "Father / Papa",     "speaker": "mohit_hi_conversational", "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind, natural Papa voice"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "ritu_hi_kids",            "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Sweet, native Hindi kids voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "chhavi_hi_kids",          "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Adorable native little girl"},
        "brother":     {"label": "Brother / Bhaiya",  "speaker": "tarun_hi_conversational", "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly gentle big brother"},
        "friend":      {"label": "Friend / Character","speaker": "ritu_hi_customer_warm",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Warm, natural talking friend"},
    },
    "en-IN": {
        "mother":      {"label": "Mother / Mom",      "speaker": "aparna_en_companion",      "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Natural, silky, soothing Mom"},
        "grandmother": {"label": "Grandmother",       "speaker": "chandrika_en_stories",     "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Classic cozy Grandma storyteller"},
        "grandfather": {"label": "Grandfather",       "speaker": "shubh_en_narration_gentle","pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Soft, warm Grandpa voice"},
        "father":      {"label": "Father / Dad",      "speaker": "dev_en_conversational",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Friendly, natural Dad voice"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "nupur_en_kids",            "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Bright, native English kid voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "sanchita_en_companion",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet, gentle young girl voice"},
        "brother":     {"label": "Brother",           "speaker": "deven_en_conversation",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Kind, cheerful big brother"},
        "friend":      {"label": "Friend / Character","speaker": "simran_en_conversation",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Warm, expressive friend"},
    },
    "ta-IN": {
        "mother":      {"label": "Mother / Amma",     "speaker": "nila_ta_customer",        "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Natural, warm Tamil Amma"},
        "grandmother": {"label": "Grandmother",       "speaker": "meenakshi_ta_narration",  "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Gentle, loving Paati storyteller"},
        "grandfather": {"label": "Grandfather",       "speaker": "vijay_ta_narration",      "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm, kind Thatha voice"},
        "father":      {"label": "Father / Appa",     "speaker": "gokul_ta_narration",      "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Calm, friendly Appa voice"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "arun_ta_customer",        "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Natural, friendly young Tamil voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "thenmozhi_ta_customer",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet, native Tamil girl"},
        "brother":     {"label": "Brother / Anna",    "speaker": "aravind_ta_ads",          "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly lively Anna"},
        "friend":      {"label": "Friend / Character","speaker": "thenmozhi_ta_customer",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Kind playful friend"},
    },
    "kn-IN": {
        "mother":      {"label": "Mother / Amma",     "speaker": "sahana_kn_customer",      "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Sweet, natural Kannada Amma"},
        "grandmother": {"label": "Grandmother",       "speaker": "hamsa_kn_narration",      "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Melodic, loving Ajji storyteller"},
        "grandfather": {"label": "Grandfather",       "speaker": "prajwal_kn_narration",    "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm, gentle Thatha voice"},
        "father":      {"label": "Father / Appa",     "speaker": "chetan_kn_conversation",  "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind, clear Appa voice"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "chaitra_kn_conversation", "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Cute, native kid voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "spoorthi_kn_customer",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet, youthful girl voice"},
        "brother":     {"label": "Brother",           "speaker": "darshan_kn_customer",     "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly gentle brother"},
        "friend":      {"label": "Friend / Character","speaker": "suchitra_kn_narration",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Warm storytelling friend"},
    },
    "mr-IN": {
        "mother":      {"label": "Mother / Aai",      "speaker": "ishita_mr_conversational","pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Warm, natural Aai"},
        "grandmother": {"label": "Grandmother",       "speaker": "mrunal_mr_narration",     "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Gentle Aaji storyteller"},
        "grandfather": {"label": "Grandfather",       "speaker": "mukul_mr_stories",        "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm Grandfather"},
        "father":      {"label": "Father / Baba",     "speaker": "nilesh_mr_conversation",  "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind, clear Baba"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "soham_mr_narration",      "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Natural young Marathi voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "rupali_mr_stories",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet story girl"},
        "brother":     {"label": "Brother",           "speaker": "nilesh_mr_conversation",  "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly brother"},
        "friend":      {"label": "Friend / Character","speaker": "neha_mr_narration",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Soft cheerful friend"},
    },
    "bn-IN": {
        "mother":      {"label": "Mother / Ma",       "speaker": "roopa_bn_conversational", "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Warm, natural Ma"},
        "grandmother": {"label": "Grandmother",       "speaker": "roopa_bn_conversational", "pace": 0.97, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Loving Thakuma"},
        "grandfather": {"label": "Grandfather",       "speaker": "arnab_bn_conversation",   "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm Dadu"},
        "father":      {"label": "Father / Baba",     "speaker": "arnab_bn_conversation",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind clear Baba"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "arnab_bn_conversation",   "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Natural young voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "roopa_bn_conversational", "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet gentle girl"},
        "brother":     {"label": "Brother / Dada",    "speaker": "arnab_bn_conversation",   "pace": 1.01, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly brother"},
        "friend":      {"label": "Friend / Character","speaker": "roopa_bn_conversational", "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Sweet playful friend"},
    },
    "gu-IN": {
        "mother":      {"label": "Mother / Mummy",    "speaker": "pooja_gu_conversational", "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Warm, natural Mummy"},
        "grandmother": {"label": "Grandmother / Ba",  "speaker": "pooja_gu_conversational", "pace": 0.97, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Loving Ba"},
        "grandfather": {"label": "Grandfather",       "speaker": "bhavik_gu_conversation",  "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm Dada"},
        "father":      {"label": "Father / Papa",     "speaker": "bhavik_gu_conversation",  "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind clear Papa"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "bhavik_gu_conversation",  "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Friendly young voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "pooja_gu_customer",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet young girl"},
        "brother":     {"label": "Brother / Bhai",    "speaker": "bhavik_gu_conversation",  "pace": 1.01, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly brother"},
        "friend":      {"label": "Friend / Character","speaker": "pooja_gu_customer",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Sweet playful character"},
    },
    "pa-IN": {
        "mother":      {"label": "Mother / Maa",      "speaker": "harpreet_pa_narration",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Warm, natural Maa"},
        "grandmother": {"label": "Grandmother",       "speaker": "harpreet_pa_narration",   "pace": 0.97, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Loving Dadi"},
        "grandfather": {"label": "Grandfather",       "speaker": "jaspal_pa_banking",       "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm Dada"},
        "father":      {"label": "Father / Papa",     "speaker": "anand_pa_conversation",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind clear Papa"},
        "little_boy":  {"label": "Little Boy / Son",  "speaker": "anand_pa_conversation",   "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Natural young voice"},
        "little_girl": {"label": "Little Girl",       "speaker": "harpreet_pa_narration",   "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet gentle girl"},
        "brother":     {"label": "Brother / Veer",    "speaker": "anand_pa_conversation",   "pace": 1.01, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly brother"},
        "friend":      {"label": "Friend / Character","speaker": "jaspal_pa_banking",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Playful friend"},
    },
    "ml-IN": {
        "mother":      {"label": "Mother / Amma",     "speaker": "anagha_ml_companion",     "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Warm, loving native Malayalam Amma"},
        "grandmother": {"label": "Grandmother / Muthassi","speaker": "nimisha_ml_companion","pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Soft, gentle Muthassi storyteller"},
        "grandfather": {"label": "Grandfather / Muthachan","speaker": "midhun_ml_companion","pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Cozy, calm Muthachan voice"},
        "father":      {"label": "Father / Achan",    "speaker": "sreejith_ml_customer",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind, clear Achan voice"},
        "little_boy":  {"label": "Little Boy / Mon",  "speaker": "midhun_ml_companion",     "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Cheerful young Malayalam voice"},
        "little_girl": {"label": "Little Girl / Mol", "speaker": "anagha_ml_companion",     "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet smiling native girl voice"},
        "brother":     {"label": "Brother / Chettan", "speaker": "sreejith_ml_customer",    "pace": 1.01, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly big brother"},
        "friend":      {"label": "Friend / Character","speaker": "nimisha_ml_companion",    "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Warm cheerful friend"},
    },
    "od-IN": {
        "mother":      {"label": "Mother / Maa",      "speaker": "rashmita_or_companion",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F08CAE", "desc": "Warm, loving native Odia Maa"},
        "grandmother": {"label": "Grandmother / Jeje Maa","speaker": "barsha_or_stories",   "pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#E8A849", "desc": "Soft, classic Odia storyteller"},
        "grandfather": {"label": "Grandfather / Jeje Bapa","speaker": "debasish_or_narration","pace": 0.98, "pitch": 0.00, "loudness": 1.00, "color": "#58B59B", "desc": "Warm, soothing Odia narrator"},
        "father":      {"label": "Father / Bapa",     "speaker": "niranjan_or_companion",   "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#22D3EE", "desc": "Kind, steady Odia Bapa"},
        "little_boy":  {"label": "Little Boy / Pua",  "speaker": "manas_or_customer",       "pace": 1.02, "pitch": 0.00, "loudness": 1.00, "color": "#A782D4", "desc": "Bright native young Odia voice"},
        "little_girl": {"label": "Little Girl / Jhia","speaker": "soumya_or_stories",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#F472B6", "desc": "Sweet story girl voice"},
        "brother":     {"label": "Brother / Bhai",    "speaker": "manas_or_customer",       "pace": 1.01, "pitch": 0.00, "loudness": 1.00, "color": "#38BDF8", "desc": "Friendly big brother"},
        "friend":      {"label": "Friend / Character","speaker": "soumya_or_stories",       "pace": 1.00, "pitch": 0.00, "loudness": 1.00, "color": "#34D399", "desc": "Warm playful storyteller"},
    },
}

# Default crisp preview cast (displayed in UI before story generation; dynamically replaced per story!)
VOICE_CASTS: Dict[str, Dict[str, Any]] = {
    code: {
        "name": meta["name"],
        "native": meta["native"],
        "cast": [
            {"role": arch["label"], "archetype": key, **{k: v for k, v in arch.items() if k != "label"}}
            for key in ("mother", "little_girl", "grandmother")
            for arch in [VOICE_ARCHETYPES[code][key]]
        ],
    }
    for code, meta in [
        ("te-IN", {"name": "Telugu", "native": "తెలుగు"}),
        ("hi-IN", {"name": "Hindi", "native": "हिन्दी"}),
        ("en-IN", {"name": "English (IN)", "native": "English"}),
        ("ta-IN", {"name": "Tamil", "native": "தமிழ்"}),
        ("kn-IN", {"name": "Kannada", "native": "ಕನ್ನಡ"}),
        ("mr-IN", {"name": "Marathi", "native": "मराठी"}),
        ("bn-IN", {"name": "Bengali", "native": "বাংলা"}),
        ("gu-IN", {"name": "Gujarati", "native": "ગુજરાતી"}),
        ("pa-IN", {"name": "Punjabi", "native": "ਪੰਜਾਬੀ"}),
        ("ml-IN", {"name": "Malayalam", "native": "മലയാളം"}),
        ("od-IN", {"name": "Odia", "native": "ଓଡ଼ିଆ"}),
    ]
}

STARTER_BOOKS: List[Dict[str, Any]] = [
    {
        "id": "veggie-trio",
        "title": "Tomato, Lady's Finger & Chili",
        "author": "Grandma's Kitchen Tale",
        "genre": "Cute Vegetable Story",
        "default_mode": "Bedtime Story",
        "fidelity": "creative",
        "accent": "#F08CAE",
        "text": "tomato, lady's finger, and little green chili inside a sunny kitchen basket — playful debate over who makes the tastiest curry, ending with teamwork and sweet laughter.",
    },
    {
        "id": "two-clever-cats",
        "title": "The Two Little Cats",
        "author": "Grandma's Bedtime Classic",
        "genre": "Cute Animal Story",
        "default_mode": "Bedtime Story",
        "fidelity": "creative",
        "accent": "#E8A849",
        "text": "two cute hungry cats find a warm butter chapati and argue cheerfully about sharing — discovering how kindness and clever teamwork beat fighting.",
    },
    {
        "id": "panchatantra-lion-rabbit",
        "title": "The Lion & the Clever Rabbit",
        "author": "Panchatantra (Public Domain)",
        "genre": "Classic Folktale",
        "default_mode": "Audio Drama",
        "fidelity": "faithful",
        "accent": "#E25D3B",
        "text": (
            "Deep inside a silent banyan forest, a proud lion named Bhasuraka frightened every animal. "
            "One morning, to protect their families, the forest friends agreed one volunteer would visit the lion's den daily. "
            "Soon came the turn of a tiny clever rabbit named Shashaka. Instead of crying, he paused by a calm stone well and smiled with a smart plan. "
            "Arriving late, Shashaka politely bowed and whispered that another lion had stopped him on the path claiming to be king. "
            "Curious and proud, Bhasuraka peered down into the clear water, mistook his own reflection for a rival, leaped inside, and vanished with a big splash! "
            "That evening, Shashaka hopped home happily under the stars, proving calm wisdom is stronger than loudness."
        ),
    },
    {
        "id": "star-counter",
        "title": "The Boy Who Counted Stars",
        "author": "Katha Studio Original",
        "genre": "Inspiring Fiction",
        "default_mode": "Bedtime Story",
        "fidelity": "faithful",
        "accent": "#58B59B",
        "text": (
            "Every night on a quiet veranda in Kumbakonam, young Arjun scribbled playful number patterns on a dusty slate while the breeze hummed lullabies. "
            "'Why chase numbers that cannot buy rice?' his worried uncle chuckled softly one rainy evening. "
            "Arjun smiled warmly and pointed at monsoon drops tapping steady rhythms on the brass pot. "
            "'Every drop hides a pattern, Uncle. If I listen gently, even silence begins to sing.' "
            "Years later, his worn notebook reached a distant university library, astonishing scholars with a village boy's gentle wonder."
        ),
    },
    {
        "id": "one-percent-habits",
        "title": "The 1% Rule (Better Every Day)",
        "author": "Non-Fiction Digest",
        "genre": "Study & Growth",
        "default_mode": "Two-Host Podcast",
        "fidelity": "faithful",
        "accent": "#22D3EE",
        "text": (
            "Most people wait for huge overnight changes — waking up at 5 AM or finishing a huge textbook in one Sunday. "
            "By Wednesday, tiredness wins. The gentle secret is tiny compounding: improve by just one percent each day. "
            "Read literally two pages right after morning tea, keep your book visible beside your pillow, and never miss two days in a row. "
            "Tiny warm routines beat exhausting willpower every single time."
        ),
    },
    {
        "id": "quiet-courage",
        "title": "The Lamp Keeper of the Pass",
        "author": "Katha Studio Original",
        "genre": "Gentle Fable",
        "default_mode": "Bedtime Story",
        "fidelity": "faithful",
        "accent": "#A782D4",
        "text": (
            "High in the misty Nilgiri hills, kind old Meera hung a single glowing brass lantern beside a curving road every twilight. "
            "Travelers laughed: 'The valley is dark for twenty miles! What can one little flame do?' "
            "Meera smiled peacefully and trimmed the wick. One stormy midnight, a weary young courier nearly slipped on the dark bend — until that steady warm light guided him safely home. "
            "'Courage is not lighting the whole sky,' Meera told him softly. 'It is refusing to let your own little corner go dark.'"
        ),
    },
]

LENGTH_PRESETS: Dict[str, Dict[str, Any]] = {
    "quick": {"label": "Quick Demo · ~2 min", "acts": 1, "lines_per_act": 8, "target_minutes": 2},
    "short": {"label": "Story Time · ~5 min", "acts": 2, "lines_per_act": 10, "target_minutes": 5},
    "full": {"label": "Bedtime Episode · ~10 min", "acts": 4, "lines_per_act": 11, "target_minutes": 10},
    "grand": {"label": "Grandmother Tale · ~13-15 min", "acts": 5, "lines_per_act": 12, "target_minutes": 14},
}


def _default_data() -> Dict[str, Any]:
    return {
        "stats": {
            "episodes_created": 0,
            "books_finished": 0,
            "streak_days": 1,
            "quiz_xp": 0,
            "minutes_listened": 0,
        },
        "episodes": [],
    }


FEATURED_DIR = Path(__file__).parent / "assets" / "featured_episode"


def _seed_featured_unlocked(data: Dict[str, Any]) -> Dict[str, Any]:
    """Seed one real pre-mastered 48 kHz gapless episode on fresh installs / Vercel cold starts."""
    meta_path = FEATURED_DIR / "episode.json"
    mp3_path = FEATURED_DIR / "full_episode.mp3"
    if not meta_path.exists() or not mp3_path.exists():
        return data
    if data.get("episodes"):
        return data
    try:
        ep = json.loads(meta_path.read_text(encoding="utf-8"))
        ep_dir = _safe_episode_dir(ep.get("id", ""))
        if ep_dir is None:
            return data
        ep_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mp3_path, ep_dir / "full_episode.mp3")
        data["episodes"] = [ep]
        data["stats"]["episodes_created"] = max(1, int(data["stats"].get("episodes_created", 0) or 0))
    except Exception:
        return data
    return data


def _load_unlocked() -> Dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EPISODES_DIR.mkdir(parents=True, exist_ok=True)
    if not STORE_PATH.exists():
        data = _seed_featured_unlocked(_default_data())
        STORE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data
    try:
        data = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        if not data.get("episodes"):
            data = _seed_featured_unlocked(data)
            if data.get("episodes"):
                STORE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data
    except json.JSONDecodeError:
        data = _seed_featured_unlocked(_default_data())
        STORE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data


def _save_unlocked(data: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STORE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_library_snapshot() -> Dict[str, Any]:
    with _LOCK:
        data = _load_unlocked()
        summaries = []
        for ep in data.get("episodes", []):
            summaries.append({
                "id": ep["id"],
                "title": ep["title"],
                "genre": ep.get("genre", "Story"),
                "mode": ep.get("mode", "Bedtime Story"),
                "fidelity": ep.get("fidelity", "creative"),
                "language_code": ep["language_code"],
                "language_name": VOICE_CASTS.get(ep["language_code"], VOICE_CASTS["en-IN"])["name"],
                "line_count": len(ep.get("lines", [])),
                "target_lines": ep.get("target_lines", len(ep.get("lines", []))),
                "acts_done": ep.get("acts_done", 1),
                "acts_total": ep.get("acts_total", 1),
                "status": ep.get("status", "ready"),
                "duration_sec": ep.get("duration_sec", 0),
                "has_full_audio": ep.get("has_full_audio", False),
                "tts_model": ep.get("tts_model", "bulbul:v4-flash"),
                "quiz_completed": ep.get("quiz_completed", False),
                "quiz_score": ep.get("quiz_score"),
                "prism": ep.get("prism", {}),
                "sweetness_audit": ep.get("sweetness_audit", {}),
                "mastering": ep.get("mastering", {}),
                "sample_rate": ep.get("sample_rate", 48000),
                "accent": ep.get("accent", "#E8A849"),
                "created_at": ep.get("created_at"),
            })
        return {
            "stats": data.get("stats", {}),
            "languages": [
                {
                    "code": code,
                    "name": info["name"],
                    "native": info["native"],
                    "cast": info["cast"],
                }
                for code, info in VOICE_CASTS.items()
            ],
            "length_presets": [
                {"id": k, **v} for k, v in LENGTH_PRESETS.items()
            ],
            "starter_books": STARTER_BOOKS,
            "episodes": summaries,
        }


def save_episode(
    *,
    episode_id: str,
    title: str,
    source_text: str,
    genre: str,
    mode: str,
    fidelity: str = "creative",
    language_code: str,
    tts_model: str,
    accent: str,
    cast: List[Dict[str, Any]],
    lines: List[Dict[str, Any]],
    takeaways: List[str],
    quiz: List[Dict[str, Any]],
    prism: Dict[str, Any],
    sweetness_audit: Optional[Dict[str, Any]] = None,
    mastering: Optional[Dict[str, Any]] = None,
    sample_rate: int = 48000,
    models_used: List[str],
    full_audio_bytes: Optional[bytes],
    line_audio_bytes: List[Optional[bytes]],
    act_outline: Optional[List[Dict[str, Any]]] = None,
    acts_done: int = 1,
    acts_total: int = 1,
    target_lines: Optional[int] = None,
    status: str = "ready",
    duration_sec: float = 0.0,
) -> Dict[str, Any]:
    ep_dir = _safe_episode_dir(episode_id)
    if ep_dir is None:
        raise ValueError("Invalid episode identifier.")
    ep_dir.mkdir(parents=True, exist_ok=True)

    has_full = False
    if full_audio_bytes:
        (ep_dir / "full_episode.mp3").write_bytes(full_audio_bytes)
        has_full = True

    stored_lines: List[Dict[str, Any]] = []
    for idx, line in enumerate(lines):
        raw_mp3 = line_audio_bytes[idx] if idx < len(line_audio_bytes) else None
        has_audio = False
        if raw_mp3:
            (ep_dir / f"line_{idx}.mp3").write_bytes(raw_mp3)
            has_audio = True
        stored_lines.append({
            **line,
            "index": idx,
            "has_audio": has_audio,
            "audio_url": f"/api/katha/episodes/{episode_id}/lines/{idx}/audio" if has_audio else None,
        })

    record: Dict[str, Any] = {
        "id": episode_id,
        "title": title,
        "source_text": source_text[:12000],
        "genre": genre,
        "mode": mode,
        "fidelity": fidelity,
        "language_code": language_code,
        "language_name": VOICE_CASTS.get(language_code, VOICE_CASTS["en-IN"])["name"],
        "tts_model": tts_model,
        "accent": accent,
        "cast": cast,
        "act_outline": act_outline or [],
        "acts_done": acts_done,
        "acts_total": acts_total,
        "target_lines": target_lines or len(stored_lines),
        "status": status,
        "duration_sec": round(duration_sec, 1),
        "lines": stored_lines,
        "takeaways": takeaways,
        "quiz": quiz,
        "prism": prism,
        "sweetness_audit": sweetness_audit or {},
        "mastering": mastering or {},
        "sample_rate": sample_rate,
        "models_used": models_used,
        "has_full_audio": has_full,
        "full_audio_url": f"/api/katha/episodes/{episode_id}/audio" if has_full else None,
        "quiz_completed": False,
        "quiz_score": None,
        "qa_history": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    with _LOCK:
        data = _load_unlocked()
        data.setdefault("episodes", []).insert(0, record)
        data["stats"]["episodes_created"] = data["stats"].get("episodes_created", 0) + 1
        data["stats"]["minutes_listened"] = data["stats"].get("minutes_listened", 0) + max(1, int(round(duration_sec / 60)))
        _save_unlocked(data)
    return record


def append_episode_act(
    episode_id: str,
    *,
    new_lines: List[Dict[str, Any]],
    new_line_audio_bytes: List[Optional[bytes]],
    full_audio_bytes: Optional[bytes],
    acts_done: int,
    duration_sec: float,
    status: str = "rendering",
    line_timings: Optional[List[Dict[str, float]]] = None,
    mastering: Optional[Dict[str, Any]] = None,
    takeaways: Optional[List[str]] = None,
    quiz: Optional[List[Dict[str, Any]]] = None,
    extra_models: Optional[List[str]] = None,
    error_message: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    ep_dir = _safe_episode_dir(episode_id)
    if ep_dir is None:
        return None
    ep_dir.mkdir(parents=True, exist_ok=True)
    if full_audio_bytes:
        (ep_dir / "full_episode.mp3").write_bytes(full_audio_bytes)

    with _LOCK:
        data = _load_unlocked()
        for ep in data.get("episodes", []):
            if ep["id"] == episode_id:
                base_idx = len(ep.get("lines", []))
                for offset, line in enumerate(new_lines):
                    idx = base_idx + offset
                    raw_mp3 = new_line_audio_bytes[offset] if offset < len(new_line_audio_bytes) else None
                    has_audio = False
                    if raw_mp3:
                        (ep_dir / f"line_{idx}.mp3").write_bytes(raw_mp3)
                        has_audio = True
                    ep.setdefault("lines", []).append({
                        **line,
                        "index": idx,
                        "has_audio": has_audio,
                        "audio_url": f"/api/katha/episodes/{episode_id}/lines/{idx}/audio" if has_audio else None,
                    })
                prev_dur = float(ep.get("duration_sec", 0.0) or 0.0)
                if line_timings and len(line_timings) == len(ep.get("lines", [])):
                    for ln, tm in zip(ep["lines"], line_timings):
                        ln["start_sec"] = tm["start_sec"]
                        ln["end_sec"] = tm["end_sec"]
                        if tm.get("duration_sec"):
                            ln["duration_sec"] = tm["duration_sec"]
                if mastering:
                    ep["mastering"] = mastering
                ep["acts_done"] = acts_done
                ep["duration_sec"] = round(duration_sec, 1)
                ep["status"] = status
                ep["has_full_audio"] = bool(full_audio_bytes or ep.get("has_full_audio"))
                if ep["has_full_audio"]:
                    ep["full_audio_url"] = f"/api/katha/episodes/{episode_id}/audio?v={acts_done}"
                if takeaways:
                    ep["takeaways"] = takeaways
                if quiz:
                    ep["quiz"] = quiz
                if extra_models:
                    for m in extra_models:
                        if m not in ep.setdefault("models_used", []):
                            ep["models_used"].append(m)
                if error_message:
                    ep["error_message"] = error_message
                delta_min = max(0, int(round((duration_sec - prev_dur) / 60)))
                data["stats"]["minutes_listened"] = data["stats"].get("minutes_listened", 0) + delta_min
                _save_unlocked(data)
                return ep
    return None


def mark_episode_status(episode_id: str, status: str, error_message: str = "") -> None:
    with _LOCK:
        data = _load_unlocked()
        for ep in data.get("episodes", []):
            if ep["id"] == episode_id:
                ep["status"] = status
                if error_message:
                    ep["error_message"] = error_message
                _save_unlocked(data)
                return


def apply_mastering_to_episode(
    episode_id: str,
    *,
    full_audio_bytes: bytes,
    line_timings: List[Dict[str, float]],
    mastering: Dict[str, Any],
    duration_sec: float,
) -> Optional[Dict[str, Any]]:
    ep_dir = _safe_episode_dir(episode_id)
    if ep_dir is None:
        return None
    ep_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "full_episode.mp3").write_bytes(full_audio_bytes)
    with _LOCK:
        data = _load_unlocked()
        for ep in data.get("episodes", []):
            if ep["id"] == episode_id:
                for idx, ln in enumerate(ep.get("lines", [])):
                    if idx < len(line_timings):
                        tm = line_timings[idx]
                        ln["start_sec"] = tm["start_sec"]
                        ln["end_sec"] = tm["end_sec"]
                        if tm.get("duration_sec"):
                            ln["duration_sec"] = tm["duration_sec"]
                ep["mastering"] = mastering
                ep["duration_sec"] = round(duration_sec, 1)
                ep["sample_rate"] = mastering.get("sample_rate_hz", 48000)
                ep["has_full_audio"] = True
                ep["full_audio_url"] = f"/api/katha/episodes/{episode_id}/audio?v=gapless"
                _save_unlocked(data)
                return ep
    return None


def get_episode(episode_id: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        data = _load_unlocked()
        for ep in data.get("episodes", []):
            if ep["id"] == episode_id:
                return ep
    return None


def get_episode_audio_path(episode_id: str, line_index: Optional[int] = None) -> Optional[Path]:
    ep_dir = _safe_episode_dir(episode_id)
    if ep_dir is None:
        return None
    if line_index is not None and (not isinstance(line_index, int) or line_index < 0 or line_index > 500):
        return None
    target = ep_dir / "full_episode.mp3" if line_index is None else ep_dir / f"line_{line_index}.mp3"
    return target if target.exists() else None


def read_episode_line_bytes(episode_id: str) -> List[Optional[bytes]]:
    ep = get_episode(episode_id)
    if not ep:
        return []
    out: List[Optional[bytes]] = []
    for ln in ep.get("lines", []):
        p = get_episode_audio_path(episode_id, int(ln["index"]))
        out.append(p.read_bytes() if p else None)
    return out


def append_qa(episode_id: str, user_q: str, answer: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    with _LOCK:
        data = _load_unlocked()
        for ep in data.get("episodes", []):
            if ep["id"] == episode_id:
                ep.setdefault("qa_history", []).append({
                    "question": user_q,
                    "answer_native": answer.get("answer_native", ""),
                    "answer_english": answer.get("answer_english", ""),
                    "speaker_role": answer.get("speaker_role", "Grandma"),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                })
                _save_unlocked(data)
                return ep
    return None


def record_quiz_completion(episode_id: str, score: int, total: int) -> Optional[Dict[str, Any]]:
    with _LOCK:
        data = _load_unlocked()
        for ep in data.get("episodes", []):
            if ep["id"] == episode_id:
                first_time = not ep.get("quiz_completed", False)
                ep["quiz_completed"] = True
                ep["quiz_score"] = f"{score}/{total}"
                if first_time:
                    data["stats"]["books_finished"] = data["stats"].get("books_finished", 0) + 1
                    data["stats"]["quiz_xp"] = data["stats"].get("quiz_xp", 0) + score * 25 + 20
                _save_unlocked(data)
                return {"episode": ep, "stats": data["stats"]}
    return None


def delete_episode(episode_id: str) -> bool:
    with _LOCK:
        data = _load_unlocked()
        before = len(data.get("episodes", []))
        data["episodes"] = [e for e in data.get("episodes", []) if e["id"] != episode_id]
        if len(data["episodes"]) == before:
            return False
        _save_unlocked(data)
    ep_dir = _safe_episode_dir(episode_id)
    if ep_dir is not None and ep_dir.exists():
        shutil.rmtree(ep_dir, ignore_errors=True)
    return True


def make_episode_id(title: str) -> str:
    slug = "".join(ch.lower() if (ch.isascii() and ch.isalnum()) else "-" for ch in (title or "story")).strip("-")
    slug = "-".join(part for part in slug.split("-") if part)[:24] or "story"
    return f"{slug}-{uuid.uuid4().hex[:6]}"
