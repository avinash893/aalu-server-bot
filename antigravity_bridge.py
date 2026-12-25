"""
Tillu Antigravity Agent Bridge
Enables Tillu to run directly on Google Antigravity's agentic runtime
using authenticated Google OAuth sessions (~/.gemini/oauth_creds.json)
with strict timeouts and an automatic circuit-breaker so commands never stall.
"""

import os
import time
import shutil
import asyncio
import logging
from typing import Optional

logger = logging.getLogger("TilluAntigravityBridge")

HOME_DIR = os.path.expanduser("~")
HOME_GEMINI = os.path.join(HOME_DIR, ".gemini")
LOCAL_GEMINI = os.path.join(os.path.dirname(__file__), ".gemini")

if os.path.exists(LOCAL_GEMINI) and not os.path.exists(HOME_GEMINI):
    try:
        shutil.copytree(LOCAL_GEMINI, HOME_GEMINI)
        logger.info(f"Copied Antigravity credentials from {LOCAL_GEMINI} to {HOME_GEMINI}")
    except Exception as e:
        logger.warning(f"Failed to copy credentials to {HOME_GEMINI}: {e}")

_SDK_AVAILABLE = False
try:
    from google.antigravity import Agent, LocalAgentConfig, CapabilitiesConfig
    _SDK_AVAILABLE = True
except ImportError:
    _SDK_AVAILABLE = False
    logger.info("google.antigravity SDK not installed in this environment; falling back to direct API mode.")

# Circuit breaker cooldown (seconds) when Antigravity OAuth/Agent fails or hangs
_COOLDOWN_UNTIL = 0.0
_CIRCUIT_COOLDOWN_SECONDS = 1800.0  # 30 minutes


def is_antigravity_available() -> bool:
    """Check if Antigravity SDK is installed, credentials exist, and circuit breaker is closed."""
    if not _SDK_AVAILABLE or time.time() < _COOLDOWN_UNTIL:
        return False
    creds_home = os.path.join(HOME_GEMINI, "oauth_creds.json")
    creds_local = os.path.join(LOCAL_GEMINI, "oauth_creds.json")
    return os.path.exists(creds_home) or os.path.exists(creds_local)


async def query_antigravity(prompt: str, system_instructions: str, author_name: str = "") -> Optional[str]:
    """
    Execute reasoning through the Google Antigravity Agent runtime (15s hard timeout).
    Returns generated agent response string, or None if unavailable/failed.
    """
    global _COOLDOWN_UNTIL
    if not is_antigravity_available():
        return None

    async def _run() -> Optional[str]:
        gemini_key = os.environ.get("GEMINI_API_KEY", "").strip() or None
        config = LocalAgentConfig(
            system_instructions=system_instructions,
            capabilities=CapabilitiesConfig(),
            api_key=gemini_key,
        )
        async with Agent(config) as agent:
            resp = await agent.chat(prompt)
            if hasattr(resp, "text"):
                res_obj = resp.text
                text = await res_obj() if callable(res_obj) else str(res_obj)
                return text.strip() if text else None
            return None

    try:
        result = await asyncio.wait_for(_run(), timeout=15.0)
        if not result:
            _COOLDOWN_UNTIL = time.time() + 300.0
        return result
    except Exception as e:
        _COOLDOWN_UNTIL = time.time() + _CIRCUIT_COOLDOWN_SECONDS
        logger.warning(f"[Antigravity Agent] Temporarily pausing bridge for 30m due to error/timeout: {e}")
        return None
