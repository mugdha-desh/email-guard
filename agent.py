"""
GmailAgent — orchestrates polling, classifying, labelling, and auto-replying.
"""

import asyncio
import time
from datetime import datetime

from config import config
from core.classifier import classify_and_analyze
from core.gmail_service import GmailService
from core.models import EmailAnalysis, EmailCategory
from utils.logger import get_logger
from utils.storage import ProcessedEmailStore

logger = get_logger(__name__)

# Map category → Gmail label name
CATEGORY_LABEL_MAP = {
    EmailCategory.SPAM: "AI/Spam",
    EmailCategory.ADVERTISEMENT: "AI/Advertisement",
    EmailCategory.PROMOTIONS: "AI/Promotions",
    EmailCategory.IMPORTANT: "AI/Important",
    EmailCategory.NOT_IMPORTANT: "AI/Not Important",
    EmailCategory.NEWSLETTER: "AI/Newsletter",
    EmailCategory.SOCIAL: "AI/Social",
    EmailCategory.UNKNOWN: "AI/Unknown",
}


class GmailAgent:
    def __init__(self):
        self.gmail = GmailService()
        self.store = ProcessedEmailStore()
        self.user_email = ""
        self.your_name = config.your_name

    async def start(self):
        config.validate()
        self.gmail.authenticate()
        profile = self.gmail.get_profile()
        self.user_email = profile.get("emailAddress", "me")
        if not self.your_name:
            self.your_name = self.user_email.split("@")[0].title()

        print(f"\n👤 Logged in as: {self.user_email}")
        print(f"⏱️  Polling every {config.poll_interval_seconds}s")
        print(f"🤖 Auto-reply: {'ENABLED' if config.auto_reply_enabled else 'DISABLED'}")
        print(f"📁 Labels will be created under AI/...\n")
        print("Watching for new emails... (Ctrl+C to stop)\n")

        while True:
            await self._poll()
            await asyncio.sleep(config.poll_interval_seconds)

    async def _poll(self):
        messages = self.gmail.list_unread_messages(
            max_results=config.max_emails_per_poll
        )

        if not messages:
            print(f"[{_now()}] No new emails.", end="\r")
            return

        new_msgs = [
            m for m in messages if not self.store.is_processed(m["id"])
        ]

        if not new_msgs:
            print(f"[{_now()}] {len(messages)} unread (already processed).", end="\r")
            return

        print(f"\n[{_now()}] 📨 {len(new_msgs)} new email(s) to process...")

        for stub in new_msgs:
            await self._process_message(stub["id"])

    async def _process_message(self, msg_id: str):
        msg = self.gmail.get_message(msg_id)
        if not msg:
            return

        headers = GmailService.extract_headers(msg)
        body = GmailService.extract_body(msg)

        sender_raw = headers.get("from", "unknown@unknown.com")
        sender_name, sender_email = _parse_sender(sender_raw)

        # Skip blocked senders
        if any(b.lower() in sender_email.lower() for b in config.blocked_senders if b):
            logger.info(f"Skipping blocked sender: {sender_email}")
            self.store.mark_processed(msg_id)
            return

        analysis = EmailAnalysis(
            msg_id=msg_id,
            thread_id=msg.get("threadId", ""),
            sender=sender_email,
            sender_name=sender_name,
            subject=headers.get("subject", "(no subject)"),
            body_preview=body[:500],
            full_body=body,
        )

        # --- AI classification ---
        analysis = classify_and_analyze(analysis, your_name=self.your_name)

        # --- Apply Gmail label ---
        label = CATEGORY_LABEL_MAP.get(analysis.category, "AI/Unknown")
        self.gmail.apply_label(msg_id, label)
        analysis.label_applied = label

        # --- Auto-reply ---
        if (
            config.auto_reply_enabled
            and analysis.auto_reply_suggested
            and analysis.auto_reply_draft
            and analysis.category in [EmailCategory(c) for c in config.auto_reply_categories]
            and sender_email.lower() != self.user_email.lower()
        ):
            sent = self.gmail.send_reply(msg, analysis.auto_reply_draft)
            analysis.auto_reply_sent = sent

        # --- Mark as read (optional — comment out to leave unread) ---
        # self.gmail.mark_as_read(msg_id)

        # --- Print results ---
        print(analysis.display())

        # --- Persist ---
        self.store.mark_processed(msg_id, {
            "category": analysis.category,
            "tone": analysis.tone,
            "priority": analysis.priority_score,
            "subject": analysis.subject,
            "sender": analysis.sender,
            "auto_reply_sent": analysis.auto_reply_sent,
        })


def _now():
    return datetime.now().strftime("%H:%M:%S")


def _parse_sender(raw: str):
    """Parse 'Name <email>' or just 'email'."""
    import re
    m = re.match(r'"?([^"<]+)"?\s*<([^>]+)>', raw)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return raw.strip(), raw.strip()
