"""
Data models for email classification and analysis results.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class EmailCategory(str, Enum):
    SPAM = "spam"
    ADVERTISEMENT = "advertisement"
    PROMOTIONS = "promotions"
    IMPORTANT = "important"
    NOT_IMPORTANT = "not_important"
    NEWSLETTER = "newsletter"
    SOCIAL = "social"
    UNKNOWN = "unknown"


class EmailTone(str, Enum):
    FORMAL = "formal"
    INFORMAL = "informal"
    URGENT = "urgent"
    FRIENDLY = "friendly"
    AGGRESSIVE = "aggressive"
    NEUTRAL = "neutral"
    APOLOGETIC = "apologetic"
    APPRECIATIVE = "appreciative"
    INQUISITIVE = "inquisitive"


@dataclass
class EmailAnalysis:
    # Raw message data
    msg_id: str
    thread_id: str
    sender: str
    sender_name: str
    subject: str
    body_preview: str  # First 500 chars
    full_body: str

    # AI-generated analysis
    category: EmailCategory = EmailCategory.UNKNOWN
    category_confidence: float = 0.0
    category_reason: str = ""

    tone: EmailTone = EmailTone.NEUTRAL
    tone_details: str = ""

    sentiment_score: float = 0.0  # -1 (negative) to +1 (positive)
    priority_score: int = 0       # 1 (low) to 5 (high)
    key_points: list[str] = field(default_factory=list)
    action_required: bool = False
    action_description: str = ""

    # Auto-reply
    auto_reply_suggested: bool = False
    auto_reply_draft: str = ""
    auto_reply_sent: bool = False

    # Gmail label applied
    label_applied: str = ""

    def display(self):
        cat_icons = {
            "spam"
            "advertisement"
            "promotions"
            "important"
            "not_important"
            "newsletter"
            "social"
            "unknown"
        }
        tone_icons = {
            "formal"
            "informal"
            "urgent"
            "friendly"
            "aggressive"
            "neutral"
            "apologetic"
            "appreciative"
            "inquisitive"
        }
        icon = cat_icons.get(self.category)
        tone_icon = tone_icons.get(self.tone)
        sentiment = "+" if self.sentiment_score >= 0 else ""

        lines = [
            f"\n{'─'*56}",
            f"  {icon} [{self.category.upper()}]  {tone_icon} Tone: {self.tone}",
            f"  From : {self.sender_name} <{self.sender}>",
            f"  Subject: {self.subject}",
            f"  Priority: {'★' * self.priority_score}{'☆' * (5 - self.priority_score)}  |  Sentiment: {sentiment}{self.sentiment_score:.2f}",
            f"  {self.category_reason}",
            f"  {self.tone_details}",
        ]
        if self.key_points:
            lines.append(f" Key points:")
            for pt in self.key_points[:3]:
                lines.append(f"      • {pt}")
        if self.action_required:
            lines.append(f" Action needed: {self.action_description}")
        if self.auto_reply_sent:
            lines.append(f" Auto-reply sent ✅")
        elif self.auto_reply_suggested:
            lines.append(f" Auto-reply drafted (not sent — disabled in config)")
        lines.append(f"{'─'*56}")
        return "\n".join(lines)
