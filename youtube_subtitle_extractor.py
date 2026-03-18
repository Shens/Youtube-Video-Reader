#!/usr/bin/env python3
"""
YouTube Subtitle Extractor
Extracts subtitles/transcripts from YouTube videos and Shorts.
"""

import sys
import re
import argparse
from urllib.parse import urlparse, parse_qs


def extract_video_id(url: str) -> str:
    """Extract video ID from various YouTube URL formats."""
    # Handle youtu.be short URLs
    if "youtu.be/" in url:
        return url.split("youtu.be/")[1].split("?")[0].split("&")[0]

    # Handle YouTube Shorts
    if "/shorts/" in url:
        return url.split("/shorts/")[1].split("?")[0].split("&")[0]

    # Handle standard youtube.com/watch?v= URLs
    parsed = urlparse(url)
    if "youtube.com" in parsed.netloc:
        qs = parse_qs(parsed.query)
        if "v" in qs:
            return qs["v"][0]

    # If input looks like a plain video ID (11 chars, alphanumeric + - _)
    if re.match(r'^[A-Za-z0-9_-]{11}$', url.strip()):
        return url.strip()

    raise ValueError(f"Could not extract video ID from: {url}")


def get_subtitles(video_url: str, language: str = None) -> dict:
    """
    Fetch subtitles for a YouTube video.

    Returns a dict with:
      - video_id: str
      - language: str
      - transcript: list of {text, start, duration}
      - full_text: plain text of all subtitles joined
    """
    from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled

    video_id = extract_video_id(video_url)

    # youtube-transcript-api >= 1.x uses instance-based API
    api = YouTubeTranscriptApi()
    transcript_list = api.list(video_id)

    # Try requested language first, then any available
    if language:
        try:
            transcript = transcript_list.find_transcript([language])
        except NoTranscriptFound:
            print(f"[!] Language '{language}' not found, trying available transcripts...")
            transcript = transcript_list.find_transcript(
                [t.language_code for t in transcript_list]
            )
    else:
        # Prefer manually created transcripts; fall back to auto-generated
        try:
            transcript = transcript_list.find_manually_created_transcript(
                [t.language_code for t in transcript_list]
            )
        except NoTranscriptFound:
            transcript = transcript_list.find_generated_transcript(
                [t.language_code for t in transcript_list]
            )

    fetched = transcript.fetch()
    # Support both object-style and dict-style entries (API version differences)
    entries = []
    for item in fetched:
        if hasattr(item, 'text'):
            entries.append({
                "text": item.text,
                "start": item.start,
                "duration": item.duration,
            })
        else:
            entries.append(item)

    full_text = " ".join(e["text"] for e in entries)

    return {
        "video_id": video_id,
        "language": transcript.language_code,
        "transcript": entries,
        "full_text": full_text,
    }


def format_timestamp(seconds: float) -> str:
    """Convert seconds to MM:SS format."""
    m = int(seconds) // 60
    s = int(seconds) % 60
    return f"{m:02d}:{s:02d}"


def print_subtitles(result: dict, show_timestamps: bool = True) -> None:
    """Print subtitles to stdout."""
    print(f"\n{'='*60}")
    print(f"Video ID : {result['video_id']}")
    print(f"Language : {result['language']}")
    print(f"{'='*60}\n")

    if show_timestamps:
        for entry in result["transcript"]:
            ts = format_timestamp(entry["start"])
            print(f"[{ts}] {entry['text']}")
    else:
        print(result["full_text"])

    print(f"\n{'='*60}")
    print(f"Total segments: {len(result['transcript'])}")
    print(f"{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Extract subtitles from a YouTube video or Shorts URL."
    )
    parser.add_argument("url", help="YouTube video URL or video ID")
    parser.add_argument(
        "-l", "--language",
        default=None,
        help="Preferred subtitle language code (e.g. en, zh, ja). Default: auto-detect.",
    )
    parser.add_argument(
        "--no-timestamps",
        action="store_true",
        help="Print plain text without timestamps.",
    )
    args = parser.parse_args()

    try:
        result = get_subtitles(args.url, language=args.language)
        print_subtitles(result, show_timestamps=not args.no_timestamps)
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
