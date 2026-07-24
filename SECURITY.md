# Security Policy

BLANKPET is designed for **single-user, local-first** operation on your own machine.

---

## Threat model

BLANKPET assumes the machine it runs on is trusted and used by one person. It is **not** designed to be exposed to a network, run multi-tenant, or accept untrusted input from other users.

| In scope | Out of scope |
|---|---|
| Keeping your data on your machine | Multi-user access control |
| Not leaking API keys through the UI or API | Hardening against a compromised local OS account |
| Not publishing personal data to Git | Network exposure (the server is localhost-only by design) |
| Bounded resource use over long uptimes | Sandboxing the AI providers you configure |

---

## What protects you

- 🌐 **Localhost-only binding** — the API listens on `127.0.0.1:8010`. It is never bound to `0.0.0.0` and is not reachable from your network.
- 🚫 **Zero telemetry** — no analytics, no crash reporting, no phone-home. The only outbound requests are:
  - the weather API (Open-Meteo, or a custom endpoint you configure),
  - Google Calendar, only if you connect it,
  - any AI provider you add yourself.
- 🔑 **API keys are masked** — `GET /admin/providers` returns keys truncated (`sk-abc…wxyz`). The full value is never sent to the browser. Saving the provider form with a blank key **keeps the stored secret** rather than overwriting it with the mask.
- 🗝 **No passwords stored** — Google Calendar uses read-only OAuth. Only a refresh token is kept; your Google password is never seen or stored.
- 📁 **Your data is gitignored** — `storage/` holds tasks, history, memory, settings and OAuth tokens and is excluded from version control.
- 🧹 **Credential hygiene by default** — `.gitignore` blocks `.env`, `*.pem`, `*.key`, `credentials.json`, `token.json`, `client_secret*.json`, and local deployment scripts (`_*.py`, `deploy_to_remote.py`) that may contain machine credentials.
- 📜 **Bounded logging** — `storage/blankpet.log` rotates at 5 MB × 3. Render diagnostics written from inside the animation loop are rate-limited to one line per minute with a 512 KB ceiling, so a persistent fault cannot fill the disk.
- 🧊 **Single-instance lock** — launching a second copy shuts the first down cleanly rather than orphaning a server holding the port.

---

## Before you publish a fork

If you push your own copy anywhere public, check these first:

```bash
# 1. Confirm no keys are set in the tracked config
python -c "import json;print([p['id'] for p in json.load(open('config/providers.json'))['providers'] if p.get('api_key')])"
# expected: []

# 2. Confirm storage/ is not tracked
git ls-files storage/ | head
# expected: no output

# 3. Grep the staged diff for credentials
git diff --cached | grep -inE "sk-[a-zA-Z0-9]{20}|password\s*=\s*[\"']"
# expected: no output
```

`config/providers.json` ships with **empty** `api_key` fields. If you add keys and intend to publish, move them to environment variables (`OPENAI_API_KEY`, etc.) — the provider chain reads those as a fallback.

---

## Known limitations

- **The admin panel has no authentication.** It is bound to localhost only, and anyone with access to your desktop session can reach it — the same person who can already see the pet. Do not port-forward or reverse-proxy it.
- **Content packs are executed as data, not code**, but they are not sanitised for display. Only add packs you trust.
- **AI providers see your chat messages.** If you configure a hosted provider, anything the keyword pools don't answer is sent to that provider. Use local Ollama if you want nothing to leave the machine.

---

## Reporting a vulnerability

Open an issue at [github.com/pavelblank/blankpet/issues](https://github.com/pavelblank/blankpet/issues).

For anything you believe is sensitive, please describe the impact without including a working exploit in the public issue, and note that a maintainer should contact you privately.
