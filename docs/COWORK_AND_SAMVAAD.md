# Optional Hosted Setup: Sarvam Voice Agents (Samvaad) & Indus Cowork

TaskMitra JARVIS × Katha Studio runs **13 live Sarvam AI models/endpoints exclusively on `SARVAM_API_KEY`**.
Two additional Sarvam platform products are workspace-hosted (not pure `SARVAM_API_KEY` REST calls):

---

## 1. Sarvam Voice Agents (Samvaad)

Our built-in **Pause & Ask** Voice Companion already runs the self-hosted Samvaad stack (`saaras:v4` → `sarvam-105b-conversations` → `bulbul:v4-flash`). To connect a hosted **Samvaad** phone/web-widget agent through [`samvaad_bridge.py`](../samvaad_bridge.py):

1. Open **https://indus.sarvam.ai/samvaad** (or your Sarvam dashboard) and create a voice agent using this system prompt:
   > You are Amma / Grandmother inside TaskMitra Katha Studio. Speak sweetly, gently, and clearly to children, babies, and students in their preferred Indian language (Telugu, Hindi, Tamil, Kannada, Malayalam, Odia, Marathi, Bengali, Gujarati, Punjabi, or Indian English). Answer questions about the current story warmly in 2–3 short sentences.
2. Copy your **API Key**, **Org ID**, **Workspace ID**, and **App ID** into `.env` (never commit them):
   ```env
   SAMVAAD_API_KEY=your_key
   SAMVAAD_ORG_ID=your_org_id
   SAMVAAD_WORKSPACE_ID=your_workspace_id
   SAMVAAD_APP_ID=your_app_id
   ```
3. Install the optional SDK locally:
   ```powershell
   .\venv\Scripts\python.exe -m pip install "sarvam-conv-ai-sdk[all]"
   ```
4. Check `GET http://127.0.0.1:8000/api/katha/voice-agent/samvaad` — `mode` switches automatically to `samvaad_cloud`.

---

## 2. Indus Cowork (Agentic Workspace)

Indus Cowork is a hosted SaaS workspace with **no Python API endpoint**, so we do **not** mock it in code.
To genuinely use Cowork alongside TaskMitra Studio:

1. Open Sarvam **Indus Cowork** and connect the public GitHub repo `Tatasuryasaipranav/taskmitra-jarvis-katha-studio`.
2. Paste this real recurring workflow prompt:
   > Every day at 9:00 AM IST, inspect `README.md`, `tests/test_studio_integrity.py`, and recent commits on `Tatasuryasaipranav/taskmitra-jarvis-katha-studio`. Summarize: (1) any new Sarvam SDK issues or version updates, (2) missing docs or test coverage, and (3) a concise 3-bullet daily hackathon build log in simple English & Telugu.
3. Only check **Cowork** on the hackathon submission form once you have actually created and run that workflow in Indus Cowork.
