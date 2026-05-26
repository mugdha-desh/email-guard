"""
Gmail AI Agent - Main Entry Point
Monitors inbox, classifies emails, analyzes tone, and auto-replies.
"""

import asyncio
import signal
import sys
from core.agent import GmailAgent
from utils.logger import get_logger

logger = get_logger(__name__)


def handle_exit(sig, frame):
    print("\n\n👋 Shutting down Gmail AI Agent...")
    sys.exit(0)


async def main():
    signal.signal(signal.SIGINT, handle_exit)
    signal.signal(signal.SIGTERM, handle_exit)

    print("=" * 60)
    print("  📬 Gmail AI Agent")
    print("  Classify · Analyze · Auto-Reply")
    print("=" * 60)

    agent = GmailAgent()

    try:
        await agent.start()
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
