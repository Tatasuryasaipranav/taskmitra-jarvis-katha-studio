# Contributing to TaskMitra JARVIS × Katha Studio

Contributions, native-language voice feedback, and bug reports are welcome!

## Local Setup

```powershell
git clone https://github.com/Tatasuryasaipranav/taskmitra-jarvis-katha-studio.git
cd taskmitra-jarvis-katha-studio
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # Add your SARVAM_API_KEY
.\venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## Guidelines

1. **Sarvam-only keys:** Do not introduce external LLM/TTS keys (Gemini, OpenAI, Anthropic, etc.).
2. **100%-native voices:** Always pair each language (`te-IN`, `hi-IN`, `ta-IN`, `kn-IN`, `ml-IN`, `od-IN`, `mr-IN`, `bn-IN`, `gu-IN`, `pa-IN`, `en-IN`) with native auditioned speakers to prevent cross-lingual accent drift.
3. **Never commit secrets or local artifacts:** Keep `.env`, `data/`, `demo/`, and temporary audio files untracked.
4. **Honest status:** Only mark hosted integrations (`Samvaad`, `Cowork`) as active when real credentials/workflows are configured.

## Verification Before Opening a PR

```powershell
.\venv\Scripts\python.exe -m py_compile app.py audio_master.py internal_audit.py jarvis_agent.py jarvis_tools.py katha_service.py library_store.py samvaad_bridge.py
node --check static/app.js
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```
