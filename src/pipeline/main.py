import sys
import os
import argparse
import logging
import json
import subprocess
import shutil
import time
from pathlib import Path

# Setup project root paths
pipeline_dir = Path(__file__).resolve().parent
src_dir = pipeline_dir.parent
project_root = src_dir.parent

sys.path.insert(0, str(src_dir))

from agents.transcriber.main import run_groq_whisper
from agents.art_director import direct_scene
from agents.critic import validate_scene_graph

logging.basicConfig(level=logging.INFO, format='%(levelname)s | %(name)s | %(message)s')
logger = logging.getLogger("MasterPipeline")

MAX_ART_DIRECTOR_RETRIES = 5
RETRY_WAIT_SECONDS = 35  # Gemini free-tier cooldown is ~26s; we give 35s buffer

def get_audio_duration_seconds(audio_path: str) -> float:
    """Uses ffprobe to get the exact duration of the audio file."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_streams",
                str(audio_path)
            ],
            capture_output=True, text=True, check=True
        )
        info = json.loads(result.stdout)
        streams = info.get("streams", [])
        for stream in streams:
            duration = stream.get("duration")
            if duration:
                return float(duration)
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError, KeyError) as e:
        logger.warning(f"ffprobe failed ({e}). Falling back to transcript-based duration estimate.")
    return 0.0


def main(audio_filename: str):
    logger.info("🎬 KINETIC TYPOGRAPHY PIPELINE INITIATED 🎬")

    # ── 1. Setup Paths ───────────────────────────────────────────────────────
    input_dir = project_root / "input" / "audio"
    output_dir = project_root / "output" / "video"
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_full_path = input_dir / audio_filename

    if not audio_full_path.exists():
        logger.error(f"Audio file not found: {audio_full_path}")
        logger.info("Please place your audio file in 'input/audio/' and re-run.")
        return

    base_name = audio_full_path.stem
    audio_duration = get_audio_duration_seconds(str(audio_full_path))
    if audio_duration > 0:
        logger.info(f"Audio duration: {audio_duration:.2f}s")
    else:
        logger.warning("Could not detect audio duration — duration will be inferred from transcript.")

    # ── 2. Transcription ─────────────────────────────────────────────────────
    logger.info("\n--- [1/4] Transcription Layer (Groq Whisper) ---")
    raw_transcript_path = src_dir / "agents" / f"{base_name}_raw.json"

    if raw_transcript_path.exists():
        logger.info(f"  ✓ Using cached transcription: {raw_transcript_path.name}")
    else:
        logger.info("  → Running Groq Whisper (word-level timestamps)...")
        raw_json = run_groq_whisper(str(audio_full_path))
        if not raw_json:
            logger.error("Transcription failed. Check GROQ_API_KEY in your .env file.")
            return
        with open(raw_transcript_path, 'w', encoding='utf-8') as f:
            json.dump(raw_json, f, indent=2)
        logger.info(f"  ✓ Transcription saved → {raw_transcript_path.name}")

    # ── 3. Copy Audio to Remotion Public Folder (sanitized filename) ─────────
    # Remotion serves files via an internal HTTP server. Spaces and special
    # characters in filenames get URL-encoded and fail to resolve. We copy
    # the audio to public/ with a clean slug name to avoid this.
    renderer_dir = src_dir / "renderer"
    public_dir = renderer_dir / "public"
    public_dir.mkdir(exist_ok=True)

    # Build a clean slug: keep only alphanumeric, dots, underscores, hyphens
    import re
    clean_stem = re.sub(r'[^\w.-]', '_', audio_full_path.stem)
    clean_stem = re.sub(r'_+', '_', clean_stem)  # collapse multiple underscores
    audio_slug = clean_stem + audio_full_path.suffix
    audio_public_path = public_dir / audio_slug
    shutil.copy(audio_full_path, audio_public_path)
    logger.info(f"  ✓ Audio staged for Remotion → renderer/public/{audio_slug}")
    audio_url = f"/{audio_slug}"

    # ── 4. Art Director → Critic Loop (with retries) ─────────────────────────
    logger.info("\n--- [2/4] Art Director Brain (Gemini 2.5 Flash) ---")
    scene_graph = None

    for attempt in range(1, MAX_ART_DIRECTOR_RETRIES + 1):
        logger.info(f"  → Art Direction attempt {attempt}/{MAX_ART_DIRECTOR_RETRIES}...")
        scene_graph = direct_scene(str(raw_transcript_path), audio_url=audio_url)

        if not scene_graph:
            if attempt < MAX_ART_DIRECTOR_RETRIES:
                logger.warning(
                    f"  ✗ Art Director failed on attempt {attempt}. "
                    f"Waiting {RETRY_WAIT_SECONDS}s for rate-limit cooldown..."
                )
                time.sleep(RETRY_WAIT_SECONDS)
            continue

        logger.info("\n--- [3/4] Editor/Critic Brain (Deterministic Validation) ---")
        if validate_scene_graph(scene_graph):
            logger.info("  ✓ SceneGraph passed all constraints!")
            break
        else:
            logger.warning(f"  ✗ SceneGraph failed validation on attempt {attempt}. Sending back to Art Director...")
            scene_graph = None
            if attempt < MAX_ART_DIRECTOR_RETRIES:
                logger.info(f"  Waiting {RETRY_WAIT_SECONDS}s before retry...")
                time.sleep(RETRY_WAIT_SECONDS)

    if not scene_graph:
        logger.error(
            f"Pipeline aborted: SceneGraph failed validation after {MAX_ART_DIRECTOR_RETRIES} attempts. "
            "Review the Critic logs above for constraint violations."
        )
        return

    # Save validated SceneGraph
    scene_graph_path = src_dir / "agents" / f"{base_name}_scene.json"
    with open(scene_graph_path, 'w', encoding='utf-8') as f:
        json.dump(scene_graph, f, indent=2)
    logger.info(f"  ✓ Validated SceneGraph saved → {scene_graph_path.name}")

    # ── 5. Remotion Render Engine ────────────────────────────────────────────
    logger.info("\n--- [4/4] Remotion Renderer Engine (Chromium) ---")

    # Inject SceneGraph as mock.json which Root.tsx reads at composition time
    shutil.copy(scene_graph_path, renderer_dir / "src" / "mock.json")
    logger.info("  ✓ SceneGraph injected into renderer/src/mock.json")

    target_out = output_dir / f"{base_name}_final.mp4"
    render_out_dir = renderer_dir / "out"
    render_out_dir.mkdir(exist_ok=True)

    logger.info("  → Spawning Remotion Chromium render (this may take a minute)...")
    try:
        subprocess.run(
            ["npm", "run", "build"],
            cwd=str(renderer_dir),
            check=True,
            env={**os.environ, "REMOTION_LOG": "verbose"}
        )
        rendered_file = renderer_dir / "out" / "video.mp4"
        if not rendered_file.exists():
            logger.error("Remotion finished but output file not found at renderer/out/video.mp4")
            return
        shutil.move(str(rendered_file), str(target_out))
        logger.info(f"\n✨ PIPELINE SUCCESS! Final video: {target_out} ✨\n")
    except subprocess.CalledProcessError as e:
        logger.error(f"Remotion render failed with exit code {e.returncode}. Check render logs above.")


if __name__ == "__main__":
    # Load .env from project root automatically
    try:
        from dotenv import load_dotenv
        load_dotenv(project_root / ".env")
        logger.info("Loaded environment from .env")
    except ImportError:
        logger.warning("python-dotenv not installed — relying on shell environment variables.")

    parser = argparse.ArgumentParser(
        description="Kinetic Typography Master Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 src/pipeline/main.py my_audio.mp3
  python3 src/pipeline/main.py speech.wav
        """
    )
    parser.add_argument("audio", help="Filename of the audio file in input/audio/ (e.g. speech.mp3)")
    args = parser.parse_args()
    main(args.audio)
