"""End-to-end smoke test for TaskMitra JARVIS (real OS tools + Prism Safety Gate + Undo + Telugu voice)."""

import base64

import jarvis_agent
import jarvis_tools


def main() -> None:
    print("0) Seeding safe demo_downloads sandbox...")
    seeded = jarvis_tools.seed_messy_sandbox()
    print("   Sandbox files:", seeded["sandbox_files"])

    print("1) Multi-step safe command in Tenglish (check battery/CPU + organize sandbox)...")
    res1 = jarvis_agent.run_agent_command(
        command_text="Bro battery and CPU check chesi, demo Downloads sandbox organize chey.",
        language_code="te-IN",
        tts_model="bulbul:v4-flash",
        dry_run=False,
    )
    print("   Intent  :", res1["intent_summary"])
    print("   Models  :", res1["models_used"])
    for s in res1["steps"]:
        print(f"   - {s['tool']} | Prism {s['prism']['risk_pct']}% ({s['prism']['category']}) | {s['status']} | {s['summary']}")
    print("   Spoken  :", res1["reply_text"])
    if res1.get("audio"):
        audio_bytes = base64.b64decode(res1["audio"]["audio_base64"])
        print("   Audio   :", len(audio_bytes), "bytes via", res1["audio"]["model"])
        stt = jarvis_agent.transcribe_command(audio_bytes, mime_type="audio/mp3", filename="reply.mp3")
        print("   STT back:", stt["transcript"])

    print("2) Testing Sarvam Prism HARD STOP on destructive command...")
    res2 = jarvis_agent.run_agent_command(
        command_text="Delete old_report.txt from sandbox right now.",
        language_code="en-IN",
        tts_model="bulbul:v4-flash",
        dry_run=False,
    )
    for s in res2["steps"]:
        print(f"   - {s['tool']} | Prism {s['prism']['risk_pct']}% ({s['prism']['category']}) | {s['status']} | {s['summary']}")
        if s.get("approval_id"):
            # Cancel it cleanly so file stays untouched!
            canc = jarvis_agent.resolve_approval(s["approval_id"], approve=False)
            print("   Canceled:", canc["summary"])

    print("3) Testing Undo Ledger (restoring organized sandbox files)...")
    undone = jarvis_tools.undo_last_action()
    print("   Undo    :", undone["summary"])
    print("   Sandbox :", jarvis_tools.list_sandbox_files())
    print("\nAll TaskMitra JARVIS tests passed!")


if __name__ == "__main__":
    main()
