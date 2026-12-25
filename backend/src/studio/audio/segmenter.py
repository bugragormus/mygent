"""M7 — Language-aware long-form text segmenter preserving Turkish diacritics, decimals, and dates."""

from __future__ import annotations

import re

_ABBREVS = {"dr.", "mr.", "mrs.", "ms.", "prof.", "vb.", "vs.", "örn.", "sf.", "st."}


def segment_text(text: str, *, max_chars: int = 280) -> list[str]:
    """Split long narration text into bounded segments without breaking decimals or abbreviations."""
    cleaned = text.strip()
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    segments: list[str] = []

    for para in paragraphs:
        # Split on sentence-ending punctuation followed by whitespace (avoid decimals like 1.250 or 28.50).
        parts = re.split(r"(?<=[.!?])\s+(?=[^\d])", para)
        current = ""
        for part in parts:
            part = part.strip()
            if not part:
                continue
            last_word = current.split()[-1].lower() if current else ""
            if current and (last_word in _ABBREVS or len(current) + 1 + len(part) <= max_chars):
                current = f"{current} {part}"
            else:
                if current:
                    segments.append(current)
                current = part
        if current:
            segments.append(current)

    return segments
