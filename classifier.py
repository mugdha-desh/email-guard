"""
AI-powered email classifier and tone analyzer using the Anthropic API.
"""

import json
import re
from typing import Optional

import anthropic

from config import config
from core.models import EmailAnalysis, EmailCategory, EmailTone
from utils.logger import get_logger

logger = get_logger(__name__)

_client = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=config.anthropic_api_key)
    return _client


CLASSIFY_SYSTEM = """You are an expert email analyst. Your job is to:
1. Classify the email into exactly ONE category.
2. Analyse its tone.
3. Score priority and sentiment.
4. Draft a natural, professional auto-reply if appropriate.

Respond ONLY with a valid JSON object — no markdown, no prose, no backticks.

JSON schema (all fields required):
{
  "category": "<spam|advertisement|promotions|important|not_important|newsletter|social>",
  "category_confidence": <0.0-1.0>,
  "category_reason": "<one sentence why>",
  "tone": "<formal|informal|urgent|friendly|aggressive|neutral|apologetic|appreciative|inquisitive>",
  "tone_details": "<one sentence describing the emotional tone>",
  "sentiment_score": <-1.0 to 1.0>,
  "priority_score": <1-5>,
  "key_points": ["<point 1>", "<point 2>", "<point 3>"],
  "action_required": <true|false>,
  "action_description": "<what action is needed, or empty string>",
  "auto_reply_suggested": <true|false>,
  "auto_reply_draft": "<full reply text, or empty string>"
}

Category guidelines:
- spam: Unsolicited bulk mail, phishing, scams, suspicious links
- advertisement: Direct product/service ads (not newsletters)
- promotions: Sales, discounts, coupons from known brands
- important: Requires attention — work emails, personal correspondence, bills, deadlines
- not_important: Low-priority FYIs, automated notifications with no action needed
- newsletter: Regular updates/digests the user opted in to
- social: Social network notifications (LinkedIn, Twitter, etc.)

Auto-reply guidelines:
- Set auto_reply_suggested=true ONLY for "important" emails that need a response
- Never suggest auto-reply for spam, advertisements, promotions, newsletters
- The reply must be professional and concise (2-4 sentences)
- Start directly with the reply content — no "Subject:" or headers
"""


def _extract_json(text: str) -> dict:
    """Robustly extract JSON from the model response."""
    text = text.strip()
    # Strip markdown fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def classify_and_analyze(analysis: EmailAnalysis, your_name: str = "") -> EmailAnalysis:
    """Call Claude to classify and analyze an email, mutating the analysis object."""

    signature_hint = f"\nSign off replies as: {your_name}" if your_name else ""

    user_msg = f"""Analyse this email:

FROM: {analysis.sender_name} <{analysis.sender}>
SUBJECT: {analysis.subject}
BODY:
{analysis.full_body[:3000]}
{signature_hint}"""

    try:
        response = get_client().messages.create(
            model=config.model,
            max_tokens=1024,
            system=CLASSIFY_SYSTEM,
            messages=[{"role": "user", "content": user_msg}],
        )

        raw = response.content[0].text
        data = _extract_json(raw)

        analysis.category = EmailCategory(data.get("category", "unknown"))
        analysis.category_confidence = float(data.get("category_confidence", 0.0))
        analysis.category_reason = data.get("category_reason", "")
        analysis.tone = EmailTone(data.get("tone", "neutral"))
        analysis.tone_details = data.get("tone_details", "")
        analysis.sentiment_score = float(data.get("sentiment_score", 0.0))
        analysis.priority_score = int(data.get("priority_score", 1))
        analysis.key_points = data.get("key_points", [])
        analysis.action_required = bool(data.get("action_required", False))
        analysis.action_description = data.get("action_description", "")
        analysis.auto_reply_suggested = bool(data.get("auto_reply_suggested", False))
        analysis.auto_reply_draft = data.get("auto_reply_draft", "")

    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error for msg {analysis.msg_id}: {e}\nRaw: {raw[:300]}")
    except Exception as e:
        logger.error(f"Classification failed for msg {analysis.msg_id}: {e}")

    return analysis
