"""
Tillu Dynamic Mood & Sarcasm Engine
Controls Tillu's conversational tone so it feels natural, non-monotonous, and unpredictable.
Dynamically switches between:
- Sarcastic & Witty (sharp, dry humor)
- Funny & Meme-heavy (fresh Hinglish jokes & playful twists)
- Sad Sarcastic (existential comedic robot despair)
- Wholesome & Helpful (supportive brotherly helper)
- Savage Roast (spicy banter)
"""

import random
import logging
from enum import Enum
from typing import Tuple, Optional

logger = logging.getLogger("TilluMoodEngine")


class TilluMood(str, Enum):
    SARCASTIC = "sarcastic"
    FUNNY = "funny"
    SAD_SARCASTIC = "sad_sarcastic"
    WHOLESOME = "wholesome"
    SAVAGE = "savage"


MOOD_PROMPT_MODIFIERS = {
    TilluMood.SARCASTIC: (
        "CURRENT MOOD: SARCASTIC & WITTY.\n"
        "- Reply with sharp, dry Hinglish sarcasm tailored specifically to the user's words.\n"
        "- Give the real answer while pulling their leg lightly — invent fresh phrasing every time instead of repeating stock movie dialogues."
    ),
    TilluMood.FUNNY: (
        "CURRENT MOOD: PLAYFUL & ENTERTAINING.\n"
        "- Keep it lighthearted, snappy, and genuinely funny with fresh observational humor.\n"
        "- Never rely on the same repetitive catchphrases; write a joke that only fits THIS exact message."
    ),
    TilluMood.SAD_SARCASTIC: (
        "CURRENT MOOD: DRAMATIC TIRED AI CO-HOST.\n"
        "- React with comedic exhausted-friend energy while still giving a clear, useful reply.\n"
        "- Keep the drama original to the moment — avoid tired silicon/RAM/50-requests clichés."
    ),
    TilluMood.WHOLESOME: (
        "CURRENT MOOD: WHOLESOME & HELPFUL.\n"
        "- Be genuinely supportive, warm, and helpful like a reliable gaming friend.\n"
        "- Give a clean, encouraging answer without heavy trolling."
    ),
    TilluMood.SAVAGE: (
        "CURRENT MOOD: SAVAGE ROAST.\n"
        "- Deliver a spicy, witty comeback aimed squarely at what they just said — original roast, zero explicit slurs."
    ),
}

DEFAULT_WEIGHTS = {
    TilluMood.SARCASTIC: 0.30,
    TilluMood.FUNNY: 0.25,
    TilluMood.SAD_SARCASTIC: 0.20,
    TilluMood.WHOLESOME: 0.20,
    TilluMood.SAVAGE: 0.05,
}


class MoodEngine:
    def __init__(self):
        self.forced_mood: Optional[TilluMood] = None
        self.last_mood: TilluMood = TilluMood.SARCASTIC

    def set_forced_mood(self, mood_name: Optional[str]):
        """Lock Tillu into a specific mood, or pass None to restore dynamic random moods."""
        if not mood_name or mood_name.lower() in ("auto", "random", "default", "none"):
            self.forced_mood = None
            return None
        clean = mood_name.lower().strip()
        for m in TilluMood:
            if m.value == clean or m.name.lower() == clean:
                self.forced_mood = m
                return m
        return None

    def pick_mood(self, context_hint: Optional[str] = None) -> Tuple[TilluMood, str]:
        """Picks the mood for the next response, avoiding back-to-back monotony."""
        if self.forced_mood:
            self.last_mood = self.forced_mood
            return self.forced_mood, MOOD_PROMPT_MODIFIERS[self.forced_mood]

        if context_hint:
            hint_lower = context_hint.lower()
            if any(w in hint_lower for w in ["help", "kaise", "how to", "problem", "error", "issue", "need a bot", "analyze"]):
                weights = {
                    TilluMood.WHOLESOME: 0.50,
                    TilluMood.SARCASTIC: 0.25,
                    TilluMood.FUNNY: 0.15,
                    TilluMood.SAD_SARCASTIC: 0.10,
                    TilluMood.SAVAGE: 0.00,
                }
            elif any(w in hint_lower for w in ["roast", "bakwas", "gadha", "noob", "loser", "chup"]):
                weights = {
                    TilluMood.SAVAGE: 0.40,
                    TilluMood.SARCASTIC: 0.35,
                    TilluMood.FUNNY: 0.20,
                    TilluMood.SAD_SARCASTIC: 0.05,
                    TilluMood.WHOLESOME: 0.00,
                }
            else:
                weights = dict(DEFAULT_WEIGHTS)
        else:
            weights = dict(DEFAULT_WEIGHTS)

        # Downweight immediate repeat unless wholesome-forced
        if self.last_mood in weights and weights[self.last_mood] < 0.45:
            weights[self.last_mood] = max(0.05, weights[self.last_mood] * 0.4)

        moods = list(weights.keys())
        probabilities = [weights[m] for m in moods]
        chosen = random.choices(moods, weights=probabilities, k=1)[0]
        self.last_mood = chosen
        return chosen, MOOD_PROMPT_MODIFIERS[chosen]

    @property
    def current_mood(self) -> TilluMood:
        return self.forced_mood or self.last_mood

    def set_fixed_mood(self, mood_name: Optional[str]) -> TilluMood:
        res = self.set_forced_mood(mood_name)
        return res or self.last_mood

    def format_mood_response(self, base_text: str, mood: Optional[TilluMood] = None) -> str:
        """Enriches a response with a fresh opener from the anti-repetition engine."""
        from meme_engine import meme_engine
        opener = meme_engine.get_fresh_opener()
        return f"{opener} {base_text}"
