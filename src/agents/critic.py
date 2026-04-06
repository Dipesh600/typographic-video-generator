import json
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CriticAgent")

def validate_scene_graph(scene_graph: dict) -> bool:
    """
    Acts as a deterministic Critic for V3 Composition Engine.
    Returns True if valid, False if it violates structural constraints.
    """
    logger.info("Critic Agent: Analyzing SceneGraph...")

    segments = scene_graph.get("segments", [])
    if not segments:
        logger.error("Critique Failed: No segments found.")
        return False

    global_fonts = scene_graph.get("globalFonts", [])
    if not global_fonts:
        logger.warning("Critique Warning: No globalFonts specified. Falling back to default system fonts context.")

    bg_color = scene_graph.get("backgroundColor")
    if not bg_color:
        logger.error("Critique Failed: No backgroundColor specified.")
        return False

    previous_end_time = -1
    all_words = []

    for idx, seg in enumerate(segments):
        words = seg.get("words", [])
        if not words:
            logger.error(f"Critique Failed: Segment {idx} has no words.")
            return False

        all_words.extend(words)

        # Temporal segment validation
        start = seg.get("startSeconds", 0)
        end = seg.get("endSeconds", 0)
        if start >= end:
            logger.error(f"Critique Failed: Segment {idx} has invalid duration (start {start} >= end {end}).")
            return False

        layout = seg.get("layoutMode")
        if layout not in ["kinetic-word", "phrase-block"]:
            logger.error(f"Critique Failed: Segment {idx} has invalid layoutMode: {layout}.")
            return False

    # Check for missing font families
    for word in all_words:
        f_family = word.get("fontFamily")
        if not f_family or f_family not in global_fonts:
             logger.warning(f"Critique Warning: Word '{word.get('text')}' uses font '{f_family}' which is not in globalFonts {global_fonts}.")

    logger.info("Critic Agent: Passed all constraints. The SceneGraph is mathematically sound for rendering.")
    return True

if __name__ == "__main__":
    import sys
    with open(sys.argv[1], 'r') as f:
        data = json.load(f)
    if not validate_scene_graph(data):
        sys.exit(1)
    sys.exit(0)
