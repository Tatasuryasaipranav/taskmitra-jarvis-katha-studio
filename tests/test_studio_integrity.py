"""Deterministic integrity tests for TaskMitra JARVIS x Katha Studio.

Covers all 10 Indian languages (+ English), native voice rosters, Sarvam product catalog,
audio_master gapless crossfade math, JARVIS OS safety allowlist, and FastAPI endpoint contracts.
Run:
    .\\venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

import numpy as np

import app as studio_app
import audio_master
import focus_sprint
import internal_audit
import jarvis_agent
import jarvis_tools
import katha_service
import library_store
import samvaad_bridge


INDIC_CODES = ["te-IN", "hi-IN", "ta-IN", "kn-IN", "mr-IN", "bn-IN", "gu-IN", "pa-IN", "ml-IN", "od-IN"]


class TestStudioIntegrity(unittest.TestCase):
    def test_ten_indian_languages_plus_english_registered(self):
        for code in ["en-IN"] + INDIC_CODES:
            self.assertIn(code, library_store.VOICE_ARCHETYPES, f"Missing archetypes for {code}")
            self.assertIn(code, library_store.VOICE_CASTS, f"Missing VOICE_CASTS for {code}")
            self.assertIn(code, jarvis_agent.LANGUAGES, f"Missing JARVIS language {code}")
        self.assertGreaterEqual(len(INDIC_CODES), 10)

    def test_malayalam_and_odia_use_native_speakers_only(self):
        for slot, cfg in library_store.VOICE_ARCHETYPES["ml-IN"].items():
            self.assertIn("_ml_", cfg["speaker"], f"ml-IN slot {slot} must be native Malayalam: {cfg}")
        for slot, cfg in library_store.VOICE_ARCHETYPES["od-IN"].items():
            self.assertIn("_or_", cfg["speaker"], f"od-IN slot {slot} must be native Odia (_or_): {cfg}")

    def test_no_kunal_kids_voice_regression(self):
        for lang, slots in library_store.VOICE_ARCHETYPES.items():
            for slot, cfg in slots.items():
                self.assertNotEqual(cfg["speaker"], "kunal_hi_kids", f"Regressed deep voice in {lang}/{slot}")

    def test_odia_dubbing_code_mapping(self):
        self.assertEqual(katha_service._dub_lang_code("od-IN"), "or-IN")
        self.assertEqual(katha_service._dub_lang_code("ml-IN"), "ml-IN")
        self.assertEqual(katha_service._dub_lang_code("te-IN"), "te-IN")

    def test_thirteen_sarvam_products_catalog(self):
        ids = {m["id"] for m in jarvis_agent.ACTIVE_MODELS}
        expected = {
            "bulbul:v4-flash",
            "bulbul:v4-pro",
            "sarvam-prism",
            "sarvam-105b",
            "sarvam-105b-conversations",
            "saaras:v4",
            "sarvam-vision",
            "mayura:v1",
            "pronunciation-dict",
            "instant-voice-cloning",
            "token-factory",
            "dictate-v1",
            "content-studio-dubbing",
        }
        self.assertTrue(expected.issubset(ids), f"Missing products: {expected - ids}")
        self.assertEqual({m["id"] for m in katha_service.ACTIVE_MODELS}, ids)

    def test_token_factory_models_present(self):
        ids = [m["id"] for m in katha_service.TOKEN_FACTORY_MODELS]
        self.assertIn("gemma4", ids)
        self.assertIn("qwen38-27b", ids)
        self.assertIn("deepseekv4.1-flash-1214", ids)

    def test_audio_master_trim_and_balance_zero_clicks(self):
        sr = audio_master.MASTER_SR
        silence = np.zeros(int(0.2 * sr), dtype=np.float32)
        t = np.linspace(0, 0.3, int(0.3 * sr), endpoint=False, dtype=np.float32)
        tone = 0.25 * np.sin(2 * np.pi * 440.0 * t).astype(np.float32)
        raw = np.concatenate([silence, tone, silence])
        start, end = audio_master._find_speech_bounds(raw)
        self.assertGreater(start, 0)
        self.assertLess(end, len(raw))
        trimmed = raw[start:end]
        self.assertLess(len(trimmed), len(raw))
        fade_n = int(audio_master.FADE_EDGE_MS * sr / 1000)
        balanced = audio_master._apply_edge_fades(audio_master._normalize_gentle(trimmed), fade_n)
        self.assertLessEqual(float(np.max(np.abs(balanced))), audio_master.MAX_PEAK + 1e-4)

    def test_health_and_routes_registered(self):
        health = studio_app.health()
        self.assertEqual(health["status"], "ok")
        self.assertGreaterEqual(len(health["models"]), 13)
        self.assertEqual(len(health["languages"]), 11)
        route_paths = {r.path for r in studio_app.app.routes}
        self.assertIn("/api/katha/dictate", route_paths)
        self.assertIn("/api/katha/episodes/{episode_id}/dub", route_paths)
        self.assertIn("/api/katha/dub/{job_id}", route_paths)
        self.assertIn("/api/katha/brainstorm", route_paths)

    def test_jarvis_allowlist_has_no_shell_exec_tool(self):
        names = {t["name"] for t in jarvis_tools.TOOL_SCHEMAS}
        for forbidden in ("run_shell", "bash", "exec_cmd", "powershell", "eval"):
            self.assertNotIn(forbidden, names)

    def test_no_non_sarvam_api_keys_referenced(self):
        with patch.dict(os.environ, {}, clear=False):
            for name in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
                for fname in ("app.py", "katha_service.py", "jarvis_agent.py", "library_store.py"):
                    with open(fname, encoding="utf-8") as fh:
                        text = fh.read()
                    self.assertNotIn(name, text, f"Unexpected key ref {name} in {fname}")

    def test_internal_audit_runs_clean(self):
        with patch.dict(os.environ, {"SARVAM_API_KEY": "unit-test-key-presence-only"}, clear=False):
            report = internal_audit.run_audit(trigger="unittest")
        self.assertIn(report["overall"], ("pass", "ok", "warn"))
        self.assertGreaterEqual(len(report["checks"]), 6)

    def test_samvaad_bridge_reports_honest_status(self):
        status = samvaad_bridge.get_samvaad_bridge_status()
        self.assertIn(status["mode"], ("samvaad_cloud", "builtin_voice_agent_pipeline"))
        self.assertEqual(status["fallback_pipeline"]["stt"], "saaras:v4")
        blueprint = samvaad_bridge.build_samvaad_session_blueprint("test-user")
        self.assertEqual(blueprint["interaction_config_template"]["user_identifier"], "test-user")
        self.assertIn("/api/katha/voice-agent/samvaad", {r.path for r in studio_app.app.routes})

    def test_path_traversal_blocked_in_library_store(self):
        for bad in ("../.env", "../../app.py", "a/b", "bad id", ""):
            self.assertIsNone(library_store._safe_episode_dir(bad))
            self.assertIsNone(library_store.get_episode_audio_path(bad))
            self.assertFalse(library_store.delete_episode(bad))

    def test_safe_error_detail_strips_raw_headers(self):
        class FakeErr(Exception):
            status_code = 404
        msg = studio_app._safe_error_detail("Dubbing status error", FakeErr("headers: {'date': 'secret'}, body: oops"))
        self.assertNotIn("headers:", msg)
        self.assertIn("404", msg)

    def test_favicon_route_returns_svg(self):
        fav = studio_app.serve_favicon()
        self.assertEqual(fav.media_type, "image/svg+xml")
        self.assertIn(b"<svg", fav.body)

    def test_focus_sprint_routes_registered(self):
        routes = {r.path for r in studio_app.app.routes}
        self.assertIn("/api/focus/plan", routes)
        self.assertIn("/api/focus/replan", routes)

    def test_focus_sprint_replan_all_done_graceful(self):
        with patch.object(focus_sprint, "_speak_coach", return_value={"audio_base64": "", "mime_type": "audio/mp3", "speaker": "x"}):
            res = focus_sprint.replan_focus_sprint(
                goal="Study Python",
                remaining_sprints=[{"title": "Ch 1", "minutes": 20, "done": True}],
                minutes_left=30,
            )
        self.assertEqual(res["sprints"], [])
        self.assertIn("complete", res["coach_script_english"].lower())

    def test_featured_episode_asset_exists_and_gapless(self):
        mp3 = library_store.FEATURED_DIR / "full_episode.mp3"
        meta = library_store.FEATURED_DIR / "episode.json"
        self.assertTrue(mp3.exists())
        self.assertGreater(mp3.stat().st_size, 500_000)
        self.assertTrue(meta.exists())
        import json
        ep = json.loads(meta.read_text(encoding="utf-8"))
        self.assertEqual(ep["mastering"]["mode"], "cinema-gapless")
        self.assertTrue(all("start_sec" in ln for ln in ep["lines"]))

    def test_seed_featured_populates_empty_store(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            with patch.object(library_store, "EPISODES_DIR", Path(td) / "episodes"):
                seeded = library_store._seed_featured_unlocked(library_store._default_data())
                self.assertEqual(len(seeded["episodes"]), 1)
                ep_id = seeded["episodes"][0]["id"]
                self.assertTrue((Path(td) / "episodes" / ep_id / "full_episode.mp3").exists())

    def test_focus_sprint_budget_and_english_script_guard(self):
        sprints = [{"minutes": 25, "break_after_min": 15} for _ in range(5)]
        fitted = focus_sprint._fit_sprints_to_budget(sprints, 120)
        self.assertLessEqual(sum(s["minutes"] + s["break_after_min"] for s in fitted), 120)
        cleaned = focus_sprint._normalize_coach_script("en-IN", "अरे तू सुरू कर", "Hey, you got this!", "Fallback")
        self.assertEqual(cleaned, "Hey, you got this!")

    def test_release_v3_shipped_metadata(self):
        health = studio_app.health()
        self.assertEqual(health["version"], "3.0.0")
        self.assertEqual(health["release_status"], "Shipped")
        self.assertEqual(health["track"], "Resolution 05: Stop Procrastinating")

    def test_manifest_and_robots_routes(self):
        manifest = studio_app.serve_manifest()
        self.assertEqual(manifest.media_type, "application/manifest+json")
        robots = studio_app.serve_robots()
        self.assertIn(b"Allow: /", robots.body)


if __name__ == "__main__":
    unittest.main()
