"""
Gmail API wrapper — handles auth, reading, and sending emails.
"""

import base64
import os
import email as email_lib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class GmailService:
    def __init__(self):
        self._service = None

    def authenticate(self):
        """Run OAuth2 flow and return authenticated Gmail service."""
        creds = None

        if os.path.exists(config.gmail_token_file):
            creds = Credentials.from_authorized_user_file(
                config.gmail_token_file, config.gmail_scopes
            )

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("Refreshing Gmail token...")
                creds.refresh(Request())
            else:
                logger.info("Starting Gmail OAuth2 flow — browser will open...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    config.gmail_credentials_file, config.gmail_scopes
                )
                creds = flow.run_local_server(port=0)

            with open(config.gmail_token_file, "w") as token:
                token.write(creds.to_json())
            logger.info("Gmail token saved.")

        self._service = build("gmail", "v1", credentials=creds)
        logger.info("✅ Gmail authenticated successfully.")
        return self._service

    @property
    def service(self):
        if self._service is None:
            self.authenticate()
        return self._service

    def get_profile(self) -> dict:
        return self.service.users().getProfile(userId="me").execute()

    def list_unread_messages(self, max_results: int = 10) -> list[dict]:
        """Return unread inbox message stubs."""
        try:
            result = (
                self.service.users()
                .messages()
                .list(
                    userId="me",
                    labelIds=["INBOX", "UNREAD"],
                    maxResults=max_results,
                )
                .execute()
            )
            return result.get("messages", [])
        except HttpError as e:
            logger.error(f"Failed to list messages: {e}")
            return []

    def get_message(self, msg_id: str) -> Optional[dict]:
        """Fetch full message by ID."""
        try:
            return (
                self.service.users()
                .messages()
                .get(userId="me", id=msg_id, format="full")
                .execute()
            )
        except HttpError as e:
            logger.error(f"Failed to get message {msg_id}: {e}")
            return None

    def mark_as_read(self, msg_id: str):
        """Remove UNREAD label."""
        try:
            self.service.users().messages().modify(
                userId="me",
                id=msg_id,
                body={"removeLabelIds": ["UNREAD"]},
            ).execute()
        except HttpError as e:
            logger.error(f"Failed to mark message {msg_id} as read: {e}")

    def apply_label(self, msg_id: str, label_name: str):
        """Apply a Gmail label (creates it if it doesn't exist)."""
        try:
            label_id = self._get_or_create_label(label_name)
            self.service.users().messages().modify(
                userId="me",
                id=msg_id,
                body={"addLabelIds": [label_id]},
            ).execute()
        except HttpError as e:
            logger.error(f"Failed to apply label '{label_name}' to {msg_id}: {e}")

    def send_reply(self, original_msg: dict, reply_body: str) -> bool:
        """Send a reply to the given message."""
        try:
            headers = {
                h["name"].lower(): h["value"]
                for h in original_msg["payload"]["headers"]
            }
            to = headers.get("from", "")
            subject = headers.get("subject", "")
            if not subject.lower().startswith("re:"):
                subject = f"Re: {subject}"
            thread_id = original_msg.get("threadId")
            msg_id_header = headers.get("message-id", "")

            mime = MIMEMultipart("alternative")
            mime["To"] = to
            mime["Subject"] = subject
            if msg_id_header:
                mime["In-Reply-To"] = msg_id_header
                mime["References"] = msg_id_header

            mime.attach(MIMEText(reply_body, "plain"))

            raw = base64.urlsafe_b64encode(mime.as_bytes()).decode()
            body = {"raw": raw, "threadId": thread_id}

            self.service.users().messages().send(userId="me", body=body).execute()
            logger.info(f"✉️  Reply sent to: {to}")
            return True
        except HttpError as e:
            logger.error(f"Failed to send reply: {e}")
            return False

    def _get_or_create_label(self, label_name: str) -> str:
        labels = (
            self.service.users().labels().list(userId="me").execute().get("labels", [])
        )
        for label in labels:
            if label["name"].lower() == label_name.lower():
                return label["id"]
        # Create it
        created = (
            self.service.users()
            .labels()
            .create(userId="me", body={"name": label_name, "labelListVisibility": "labelShow", "messageListVisibility": "show"})
            .execute()
        )
        logger.info(f"Created Gmail label: {label_name}")
        return created["id"]

    @staticmethod
    def extract_body(msg: dict) -> str:
        """Extract plain-text body from a message payload."""
        payload = msg.get("payload", {})
        return GmailService._parse_part(payload)

    @staticmethod
    def _parse_part(part: dict) -> str:
        mime_type = part.get("mimeType", "")
        body_data = part.get("body", {}).get("data", "")

        if mime_type == "text/plain" and body_data:
            return base64.urlsafe_b64decode(body_data).decode("utf-8", errors="replace")

        # Recurse into multipart
        if mime_type.startswith("multipart"):
            for sub in part.get("parts", []):
                text = GmailService._parse_part(sub)
                if text:
                    return text

        # Fallback: try HTML and strip tags
        if mime_type == "text/html" and body_data:
            html = base64.urlsafe_b64decode(body_data).decode("utf-8", errors="replace")
            import re
            return re.sub(r"<[^>]+>", " ", html).strip()

        return ""

    @staticmethod
    def extract_headers(msg: dict) -> dict:
        """Return a flat dict of headers."""
        return {
            h["name"].lower(): h["value"]
            for h in msg.get("payload", {}).get("headers", [])
        }
