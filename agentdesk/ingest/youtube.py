"""YouTube audio extraction and metadata using yt-dlp."""
from __future__ import annotations

import os
import tempfile
from typing import Any

from agentdesk.core.logging import get_logger

logger = get_logger(__name__)


def download_youtube_audio(url: str) -> tuple[str, dict[str, Any]]:
    """Download audio from YouTube and extract video metadata.
    
    Returns (audio_file_path, metadata_dict).
    """
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("yt-dlp is required to download YouTube audio.")

    temp_dir = tempfile.mkdtemp(prefix="agd_yt_")
    out_tmpl = os.path.join(temp_dir, "%(id)s.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": out_tmpl,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "128",
            }
        ],
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        base, _ = os.path.splitext(filename)
        audio_path = f"{base}.mp3"

        metadata = {
            "title": info.get("title", "YouTube Video"),
            "duration": info.get("duration", 0),
            "duration_string": info.get("duration_string", ""),
            "thumbnail": info.get("thumbnail", ""),
            "channel": info.get("uploader", ""),
            "webpage_url": info.get("webpage_url", url),
        }

        return audio_path, metadata
