"""
BLANKPET Google Calendar Integration
=====================================
Read-only OAuth2 sync of the user's Google Calendar into calendar_events.json,
the same file the desktop pet already reads for reminders/events.

Setup (done once, by the user, in the admin page):
  1. Create a project at https://console.cloud.google.com/
  2. Enable the "Google Calendar API"
  3. Create OAuth2 credentials (Application type: Desktop app or Web app)
     - If Web app: add http://127.0.0.1:8010/api/google/callback as an authorized redirect URI
  4. Paste the Client ID + Client Secret into the admin page's Google Calendar card

Nothing here ever asks for or stores a Google password — only an OAuth token
that the user grants themselves via Google's own consent screen.
"""
import json
import time
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("blankpet.integrations.google_calendar")

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
REDIRECT_URI = "http://127.0.0.1:8010/api/google/callback"


class GoogleCalendarModule:
    def __init__(self, storage_dir: Path, config_dir: Path):
        self.storage_dir = Path(storage_dir)
        self.config_dir = Path(config_dir)
        self.creds_file = self.config_dir / "google_oauth.json"       # client_id/secret (admin-entered)
        self.token_file = self.storage_dir / "google_token.json"       # OAuth token (after consent)
        self.events_file = self.storage_dir / "calendar_events.json"   # shared with the pet

    # ─── Credentials (client_id/secret entered via admin form) ───

    def has_client_credentials(self) -> bool:
        if not self.creds_file.exists():
            return False
        try:
            data = json.loads(self.creds_file.read_text(encoding="utf-8"))
            return bool(data.get("client_id")) and bool(data.get("client_secret"))
        except Exception:
            return False

    def save_client_credentials(self, client_id: str, client_secret: str):
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.creds_file.write_text(json.dumps({
            "client_id": client_id.strip(),
            "client_secret": client_secret.strip(),
        }, indent=2), encoding="utf-8")

    def clear_client_credentials(self):
        if self.creds_file.exists():
            self.creds_file.unlink()

    def _client_config(self) -> dict:
        data = json.loads(self.creds_file.read_text(encoding="utf-8"))
        return {
            "web": {
                "client_id": data["client_id"],
                "client_secret": data["client_secret"],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [REDIRECT_URI],
            }
        }

    # ─── Connection status ───

    def is_connected(self) -> bool:
        return self.token_file.exists()

    def disconnect(self):
        if self.token_file.exists():
            self.token_file.unlink()

    # ─── OAuth flow ───

    def get_auth_url(self) -> str:
        from google_auth_oauthlib.flow import Flow
        flow = Flow.from_client_config(self._client_config(), scopes=SCOPES, redirect_uri=REDIRECT_URI)
        auth_url, _ = flow.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true")
        return auth_url

    def handle_callback(self, full_callback_url: str):
        from google_auth_oauthlib.flow import Flow
        flow = Flow.from_client_config(self._client_config(), scopes=SCOPES, redirect_uri=REDIRECT_URI)
        flow.fetch_token(authorization_response=full_callback_url)
        creds = flow.credentials
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text(creds.to_json(), encoding="utf-8")

    def _get_credentials(self):
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        creds = Credentials.from_authorized_user_file(str(self.token_file), SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self.token_file.write_text(creds.to_json(), encoding="utf-8")
        return creds

    # ─── Sync ───

    def sync_events(self, days_ahead: int = 30) -> dict:
        """Pull upcoming Google Calendar events and merge into calendar_events.json.
        Google-sourced events are tagged so re-syncing updates them instead of duplicating."""
        try:
            from googleapiclient.discovery import build
            creds = self._get_credentials()
            service = build("calendar", "v3", credentials=creds)

            now = time.time()
            time_min = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
            time_max = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + days_ahead * 86400))

            result = service.events().list(
                calendarId="primary", timeMin=time_min, timeMax=time_max,
                singleEvents=True, orderBy="startTime", maxResults=100,
            ).execute()
            google_events = result.get("items", [])

            existing = []
            if self.events_file.exists():
                try:
                    existing = json.loads(self.events_file.read_text(encoding="utf-8"))
                    if not isinstance(existing, list):
                        existing = []
                except Exception:
                    existing = []

            # Drop previously-synced Google events, then re-add the fresh set
            existing = [e for e in existing if e.get("source") != "google"]

            for ev in google_events:
                start = ev.get("start", {})
                start_iso = start.get("dateTime") or start.get("date")
                if not start_iso:
                    continue
                start_ts = _parse_iso_to_epoch(start_iso)
                existing.append({
                    "id": f"google-{ev.get('id')}",
                    "title": ev.get("summary", "(no title)"),
                    "start_time": start_ts,
                    "end_time": start_ts + 3600,
                    "description": ev.get("description", ""),
                    "category": "google",
                    "source": "google",
                    "created": now,
                })

            self.events_file.parent.mkdir(parents=True, exist_ok=True)
            self.events_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")

            return {"success": True, "synced": len(google_events), "last_synced": now}
        except Exception as e:
            logger.error(f"Google Calendar sync failed: {e}")
            return {"success": False, "error": str(e)}


def _parse_iso_to_epoch(iso_str: str) -> float:
    """Parse a Google Calendar dateTime/date string (with or without timezone) to epoch seconds."""
    import datetime
    try:
        if "T" in iso_str:
            dt = datetime.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        else:
            dt = datetime.datetime.fromisoformat(iso_str)
        return dt.timestamp()
    except Exception:
        return time.time()
