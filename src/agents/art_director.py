import json
import logging
import uuid
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
from google import genai
from google.genai import types
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ArtDirectorAgent")

# --- SceneGraph Pydantic Schemas to Enforce Structured JSON ---

class SceneWord(BaseModel):
    id: str = Field(description="Unique incremental ID like w1, w2")
    text: str = Field(description="The word text")
    startSeconds: float = Field(description="From transcript")
    endSeconds: float = Field(description="From transcript")
    modularScaleLevel: int = Field(description="Typographic modular scale index. -1=Filler, 0=Context/Base, 1=Chapter, 2=Highlight, 3=Mega Hook.")
    fontWeight: str = Field(description="One of: 'Regular', 'Medium', 'SemiBold', 'Bold', 'ExtraBold', 'Black'")
    fontFamily: str = Field(description="The exact name of the Google Font to use for this word")
    color: str = Field(description="CSS color")
    intent: str = Field(description="Animation intent: 'snappy', 'smooth', 'aggressive', 'float'")
    italic: Optional[bool] = Field(default=False, description="Whether the word is italicized")

class SceneSegment(BaseModel):
    id: str = Field(description="Unique segment ID")
    layoutMode: str = Field(description="'kinetic-word' (explodes center screen word by word) or 'phrase-block' (sentence appears together as a stylish composition)")
    startSeconds: float = Field(description="Start time of the segment")
    endSeconds: float = Field(description="End time of the segment")
    words: List[SceneWord]

class SceneGraph(BaseModel):
    audioUrl: str
    globalFonts: List[str] = Field(description="List of Google Font names used in this scene (e.g. ['Inter', 'Playfair Display', 'Cinzel'])")
    backgroundColor: str = Field(description="The hex color of the background")
    segments: List[SceneSegment]

# --- Agent System Prompt ---

SYSTEM_PROMPT = """
You are a world-class Motion Design Art Director at a top creative agency (think: Bloomberg Originals, Vice, or Pentagram). You are generating a PREMIUM, AWARD-WINNING kinetic typography video for social media (TikTok/Reels/YouTube Shorts — 1080x1920 portrait).

We have upgraded our engine. Forget the chaotic infinite grid. You are now a COMPOSITION DIRECTOR.

Your job: Take a raw word-level transcript and chunk it into cinematic `SceneSegments`. Every decision must be beautiful, intentional, and editorial. Zero AI slop.

════════════════════════════════════════
YOUR CREATIVE FREEDOM & THE V3 ENGINE
════════════════════════════════════════
You have TOTAL FREEDOM over aesthetics:
1.  **Fonts**: Pick the `globalFonts` to load (Google Fonts). You must pick at least 2 contrasting fonts (e.g., a clean Sans-Serif like "Inter" or "Outfit", and a premium luxury Serif like "Playfair Display", "Cinzel", or "Cormorant Garamond").
2.  **Colors**: Set a beautiful `backgroundColor` (could be dark slate, cream, deep emerald, etc.) and assign text colors. Use a premium, curated palette. Avoid generic primary colors. Use Hex codes.

════════════════════════════════════════
RULE 1 — SEGMENT CHUNKING (The Secret to Good Motion)
════════════════════════════════════════
Human eyes hate chaos. Do NOT animate every single word the exact same way.
Chunk the transcript into logical `SceneSegment`s based on natural speech pauses and meaning.

For each segment, choose a `layoutMode`:
*   `kinetic-word`: Use this for fast, punchy intros or emphasis ("Yo - yo - yo!"). It slams words into the absolute center of the screen, one replacing the other. High energy.
*   `phrase-block`: Use this for everything else (explanations, sentences). It organizes the segment's words into a beautifully spaced text block/paragraph. The words will magically stagger-reveal sequentially, but the composition stays visually anchored.

════════════════════════════════════════
RULE 2 — TYPOGRAPHIC HIERARCHY (The "Highlight" Rule)
════════════════════════════════════════
Inside ANY segment (especially `phrase-block`), you must act like a designer highlighting key subjects.

*   **FILLER WORDS** (the, and, so, what's): `modularScaleLevel` -1, neutral color, `fontWeight` "Regular", simple Sans-Serif font.
*   **CONTEXT WORDS**: `modularScaleLevel` 0, `fontWeight` "Medium" or "SemiBold", neutral color.
*   **HIGHLIGHT / MEGA HOOKS** (The 1-2 most important words in the segment): `modularScaleLevel` 2 or 3 (for absolute impact), contrasting font (e.g., your Serif font), set `italic` to true if it looks stylish, use your Accent Color, and use `fontWeight` "Black" or "Regular" depending on the font's vibe.

════════════════════════════════════════
RULE 3 — ANIMATION INTENTS (Physics Profiles)
════════════════════════════════════════
Choose the `intent` that MATCHES the energy of the word:
*   `aggressive` — Explosive scale-in, heavy mass. For MEGA HOOKS.
*   `snappy`     — Very fast spring, crisp entry. For fast connectors or verbs.
*   `smooth`     — Clean, confident slide. For standard phrase-block words.
*   `float`      — Gentle drift upward. For emotional or slow delivery.

════════════════════════════════════════
FINAL CHECKLIST before outputting JSON:
════════════════════════════════════════
✓ Are `globalFonts` accurately named Google Fonts?
✓ Are segments structured sequentially with no temporal overlap?
✓ Did you use `phrase-block` for longer sentences to avoid chaotic flashing?
✓ Is there a massive contrast in `modularScaleLevel` between filler words (-1) and HIGHLIGHT words (2 or 3)?
✓ Did you use the secondary contrasting font (`fontFamily`) for the HIGHLIGHT words?
"""

def direct_scene(transcript_path: str, audio_url: str = "audio.mp3") -> dict:
    try:
        with open(transcript_path, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
    except Exception as e:
        logger.error(f"Failed to read transcript: {e}")
        return None

    words_list = raw_data.get("words", [])
    if not words_list:
        logger.error("No words list found in transcript JSON.")
        return None

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        logger.error("GEMINI_API_KEY not found in environment!")
        return None

    # Use the specific model requested by user
    client = genai.Client(api_key=api_key)

    prompt_context = f"{SYSTEM_PROMPT}\n\nHere is the raw timestamped transcript to map to the Canvas:\n{json.dumps(words_list, indent=2)}\n\nGenerate the complete SceneGraph using the schema."

    logger.info("Sending transcript to Gemini Art Director...")
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash', # Reverting to flash to avoid free tier quota blocks
            contents=prompt_context,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SceneGraph,
                temperature=0.7 # Increased temperature for more creative freedom on palettes/fonts
            )
        )

        # Parse the structured JSON output
        scene_graph_data = json.loads(response.text)
        scene_graph_data['audioUrl'] = audio_url
        return scene_graph_data

    except Exception as e:
        logger.error(f"Art Director Agent failed: {e}")
        return None

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("transcript", help="Path to raw whisper JSON")
    parser.add_argument("--audio", default="audio.mp3", help="Audio URL for remotion")
    args = parser.parse_args()

    result = direct_scene(args.transcript, args.audio)
    if result:
        out_path = Path(args.transcript).with_name(Path(args.transcript).stem + "_scene.json")
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2)
        logger.info(f"Success! Output saved to {out_path}")
