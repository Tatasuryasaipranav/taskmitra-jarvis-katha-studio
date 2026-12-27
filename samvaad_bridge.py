"""Optional Sarvam Voice Agents (Samvaad) bridge using `sarvam-conv-ai-sdk`.

Works in two honest modes:
1. Built-in Mode (active by default with SARVAM_API_KEY only):
   Uses the exact same Sarvam Listen → Think → Speak stack (`saaras:v4` → `sarvam-105b-conversations` → `bulbul:v4-flash`).
2. Hosted Samvaad Cloud Mode (activates automatically when SAMVAAD_API_KEY, SAMVAAD_ORG_ID,
   SAMVAAD_WORKSPACE_ID, and SAMVAAD_APP_ID are set and `sarvam-conv-ai-sdk` is installed).
"""

from __future__ import annotations

import importlib.util
import os
from typing import Any, Dict


def _env_present(name: str) -> bool:
    return bool(os.getenv(name, "").strip())


def get_samvaad_bridge_status() -> Dict[str, Any]:
    sdk_installed = importlib.util.find_spec("sarvam_conv_ai_sdk") is not None
    env_flags = {
        "SAMVAAD_API_KEY": _env_present("SAMVAAD_API_KEY"),
        "SAMVAAD_ORG_ID": _env_present("SAMVAAD_ORG_ID"),
        "SAMVAAD_WORKSPACE_ID": _env_present("SAMVAAD_WORKSPACE_ID"),
        "SAMVAAD_APP_ID": _env_present("SAMVAAD_APP_ID"),
    }
    configured = all(env_flags.values())
    return {
        "mode": "samvaad_cloud" if (sdk_installed and configured) else "builtin_voice_agent_pipeline",
        "sdk_package": "sarvam-conv-ai-sdk",
        "sdk_installed": sdk_installed,
        "credentials_configured": configured,
        "env_present": env_flags,
        "docs_url": "https://docs.sarvam.ai/voice-agents/deploy/sdks/python",
        "fallback_pipeline": {
            "stt": "saaras:v4",
            "llm": "sarvam-105b-conversations",
            "tts": "bulbul:v4-flash",
            "sample_rate_hz": 48000,
        },
        "install_cmd": 'pip install "sarvam-conv-ai-sdk[all]"',
    }


def build_samvaad_session_blueprint(user_id: str = "katha-listener") -> Dict[str, Any]:
    """Return a non-secret Samvaad `InteractionConfig` blueprint for client/local runs."""
    status = get_samvaad_bridge_status()
    return {
        "ready": bool(status["sdk_installed"] and status["credentials_configured"]),
        "status": status,
        "interaction_config_template": {
            "user_identifier_type": "CUSTOM",
            "user_identifier": user_id,
            "org_id": "<SAMVAAD_ORG_ID>" if not status["env_present"]["SAMVAAD_ORG_ID"] else "configured",
            "workspace_id": "<SAMVAAD_WORKSPACE_ID>" if not status["env_present"]["SAMVAAD_WORKSPACE_ID"] else "configured",
            "app_id": "<SAMVAAD_APP_ID>" if not status["env_present"]["SAMVAAD_APP_ID"] else "configured",
        },
    }
