# Security Policy

## Reporting a Vulnerability

Please do **not** open a public issue containing API keys, personal audio clips, or exploitable details. Instead, contact the repository maintainer via GitHub or open a private security advisory on this repository.

## Built-In Security Controls

- **Zero hardcoded secrets:** `SARVAM_API_KEY` (and optional `SAMVAAD_*`) are loaded strictly from environment variables and ignored by `.gitignore` and `.vercelignore`.
- **Single AI provider:** Zero non-Sarvam model API keys are referenced or accepted.
- **No arbitrary shell execution:** `jarvis_tools.py` restricts OS automation to 16 explicit allowlisted tools scored by `sarvam-prism` before execution; destructive actions require human Approve / Cancel confirmation.
- **Path traversal prevention:** `library_store._safe_episode_dir()` validates episode identifiers via regex allowlist and resolved directory containment.
- **Resource limits:** Base64 audio payloads are capped at `16M` characters; uploads are capped at `15 MB` per file and `25 MB` / `10` files combined.
- **Safe error messages:** Raw upstream HTTP headers and SDK stack internals are stripped before returning HTTP error responses.
- **HTTP security headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy: microphone=(self)`.
- **Voice cloning consent:** `/api/katha/voices/clone` rejects uploads unless explicit permission (`consent=true`) is confirmed.

## Recommended Post-Clone Hygiene

Always use your own Sarvam AI key in `.env` (or platform secret storage) and rotate any key that was ever pasted into logs or chat transcripts.
