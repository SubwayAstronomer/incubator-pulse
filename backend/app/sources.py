"""Where founder updates come from: a folder of JSON exports (demo, tests) or a Gmail label."""

import base64
import json
from dataclasses import dataclass
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path


@dataclass
class IncomingUpdate:
    id: str
    sender: str
    subject: str
    received_on: date
    body: str


class DirectorySource:
    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def fetch(self) -> list[IncomingUpdate]:
        out = []
        for p in sorted(self.folder.glob("*.json")):
            r = json.loads(p.read_text(encoding="utf-8"))
            out.append(IncomingUpdate(r["id"], r["from"], r["subject"], date.fromisoformat(r["date"][:10]), r["body"]))
        return out


class GmailSource:
    """Reads plain-text mail under a label (e.g. 'founder-updates'). Token from the same OAuth flow as other Workspace apps."""

    def __init__(self, token_path: Path, label: str = "founder-updates"):
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(str(token_path), ["https://www.googleapis.com/auth/gmail.readonly"])
        self.gmail = build("gmail", "v1", credentials=creds, cache_discovery=False)
        self.label = label

    def fetch(self) -> list[IncomingUpdate]:
        resp = self.gmail.users().messages().list(userId="me", q=f"label:{self.label} newer_than:90d", maxResults=100).execute()
        out = []
        for ref in resp.get("messages", []):
            msg = self.gmail.users().messages().get(userId="me", id=ref["id"], format="full").execute()
            headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
            out.append(IncomingUpdate(ref["id"], headers.get("from", ""), headers.get("subject", ""), parsedate_to_datetime(headers["date"]).date(), _plain(msg["payload"])))
        return out


def _plain(part: dict) -> str:
    if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", "replace")
    return "".join(_plain(p) for p in part.get("parts", []) or [])
