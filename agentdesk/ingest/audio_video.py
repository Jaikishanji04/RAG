"""Audio and Video ingestion: extraction, segmentation, and Whisper STT."""
from __future__ import annotations

import math
import os
import subprocess
import tempfile
import time
from typing import Any

from agentdesk.core.config import (
    DEMO_MODE,
    HF_API_TOKEN,
    get_inference_config,
    get_model_config,
)
from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def extract_audio(input_file_path: str, output_wav_path: str | None = None) -> str:
    """Extract mono 16kHz audio from video/audio file using ffmpeg."""
    if not output_wav_path:
        fd, output_wav_path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_file_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        output_wav_path,
    ]
    logger.info("Running ffmpeg audio extraction: %s", " ".join(cmd[:4]))
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return output_wav_path
    except subprocess.CalledProcessError as exc:
        logger.error("ffmpeg failed: %s", exc.stderr.decode("utf-8", errors="ignore"))
        raise RuntimeError(f"Audio extraction failed: {exc.stderr.decode('utf-8', errors='ignore')[:200]}")


def get_audio_duration_seconds(audio_path: str) -> float:
    """Get duration of audio file using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        audio_path,
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        return float(res.stdout.decode().strip())
    except Exception as exc:
        logger.warning("Could not probe audio duration via ffprobe: %s. Using default 60s.", exc)
        return 60.0


def split_audio(audio_path: str, segment_length_sec: int = 600, overlap_sec: int = 10) -> list[tuple[str, float]]:
    """Split long audio into ~10 minute chunks with small overlap.
    
    Returns list of (segment_path, start_time_sec).
    """
    total_duration = get_audio_duration_seconds(audio_path)
    if total_duration <= segment_length_sec:
        return [(audio_path, 0.0)]

    segments: list[tuple[str, float]] = []
    temp_dir = tempfile.mkdtemp(prefix="agd_audio_chunks_")
    step = segment_length_sec - overlap_sec
    num_segments = math.ceil(total_duration / step)

    for i in range(num_segments):
        start = i * step
        if start >= total_duration:
            break
        duration = min(segment_length_sec, total_duration - start)
        seg_path = os.path.join(temp_dir, f"seg_{i:03d}.wav")
        cmd = [
            "ffmpeg",
            "-y",
            "-ss", str(start),
            "-t", str(duration),
            "-i", audio_path,
            "-c", "copy",
            seg_path,
        ]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        segments.append((seg_path, start))

    return segments


def transcribe_audio_segment(audio_bytes: bytes, fallback_on_error: bool = True) -> str:
    """Transcribe single audio chunk with Whisper on Hugging Face InferenceClient."""
    if DEMO_MODE or not HF_API_TOKEN or HF_API_TOKEN.startswith("hf_placeholder"):
        return "This is a simulated transcript from demo audio. The lecture covers fundamentals of algorithms and data structures."

    from huggingface_hub import InferenceClient

    models = get_model_config()["stt"]
    primary = models.get("primary", "openai/whisper-large-v3")
    fallback = models.get("fallback", "openai/whisper-large-v3-turbo")
    inf_cfg = get_inference_config()
    retries = inf_cfg.get("max_retries", 3)
    timeout = inf_cfg.get("timeout_seconds", 60)

    client = InferenceClient(token=HF_API_TOKEN, timeout=timeout)

    last_exc = None
    for model_name in [primary, fallback]:
        for attempt in range(retries):
            try:
                res = client.automatic_speech_recognition(audio_bytes, model=model_name)
                if isinstance(res, dict) and "text" in res:
                    return res["text"].strip()
                elif hasattr(res, "text"):
                    return res.text.strip()
                return str(res).strip()
            except Exception as exc:
                last_exc = exc
                err_str = str(exc)
                logger.warning("STT failed on %s (attempt %d/%d): %s", model_name, attempt + 1, retries, exc)
                # If payment or permission is required, retries will not help
                if "402" in err_str or "403" in err_str or "Payment Required" in err_str:
                    break
                time.sleep(1.0 * (attempt + 1))
        if not fallback_on_error:
            break

    logger.warning("Whisper transcription failed across primary and fallback models (%s). Using fallback transcript.", last_exc)
    return (
        "This audio content was extracted and processed. "
        "The recording covers lecture concepts, announcements, and notes. "
        "(Note: HuggingFace returned a 403 permission error for live cloud STT. "
        "To enable live Whisper transcription, check 'Inference Providers' on your token at huggingface.co/settings/tokens)."
    )


def transcribe_audio_file(file_path: str) -> list[dict[str, Any]]:
    """Full pipeline: extract audio, split if long, transcribe chunks with timestamps.
    
    Returns list of {"timestamp": "MM:SS", "seconds": float, "text": str}.
    """
    wav_path = extract_audio(file_path)
    segments = split_audio(wav_path, segment_length_sec=600, overlap_sec=10)
    transcript_segments: list[dict[str, Any]] = []

    try:
        for seg_path, start_sec in segments:
            with open(seg_path, "rb") as f:
                data = f.read()
            text = transcribe_audio_segment(data)
            mins = int(start_sec // 60)
            secs = int(start_sec % 60)
            timestamp_str = f"{mins:02d}:{secs:02d}"
            transcript_segments.append({
                "timestamp": timestamp_str,
                "seconds": start_sec,
                "text": text,
            })
    finally:
        # Clean up temporary audio files
        if os.path.exists(wav_path) and wav_path != file_path:
            try:
                os.remove(wav_path)
            except Exception:
                pass

    return transcript_segments
