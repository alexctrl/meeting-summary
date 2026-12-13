"""Meeting summary with Google Gemini (FR-04, ADR-002, ADR-003)."""
from __future__ import annotations

import logging
import re
import time
from pathlib import Path

from pydantic import BaseModel, Field

from .config import settings
from .storage import now_iso, write_json
from .transcribe import fmt_ts

log = logging.getLogger("meeting_summary.summarize")


# ---- response schema (mirrors contracts.md → Summary, minus metadata) -------------------------

class SummaryItem(BaseModel):
    text: str
    segment_ids: list[int] = Field(description="IDs of the transcript lines that support this item")


class ActionItem(BaseModel):
    task: str
    owner: str = Field(description='Person responsible, or "" if not stated')
    due: str = Field(description='Deadline as said in the meeting, or "" if not stated')
    segment_ids: list[int]


class Chapter(BaseModel):
    title: str
    summary: str
    start_segment_id: int
    end_segment_id: int


class MeetingSummary(BaseModel):
    title: str
    tldr: str = Field(description="2-4 sentence overview of the whole meeting")
    key_points: list[SummaryItem]
    decisions: list[SummaryItem]
    action_items: list[ActionItem]
    open_questions: list[SummaryItem]
    chapters: list[Chapter] = Field(description="Consecutive topical sections covering the meeting in order")


SYSTEM = """You summarise meeting transcripts.
The transcript is given as lines "[<id> | <hh:mm:ss>] <text>".
Rules:
- Write everything in the SAME LANGUAGE the transcript text is written in (the speech recogniser guessed
  "{lang}"; if the text is clearly in another language, follow the text).
- Every key point, decision, action item and open question MUST cite the ids of the transcript lines
  that support it in "segment_ids" (1-5 ids, the most relevant ones). Only use ids that exist.
- Chapters are consecutive topical sections in chronological order that together cover the meeting;
  give each the id of its first and last line.
- Decisions are things explicitly agreed. Action items are concrete tasks someone will do.
- Be faithful: do not invent facts, names or dates that are not in the transcript. Use "" for unknown owner/due.
- Empty lists are fine when a section does not apply."""


class SummaryError(Exception):
    pass


def _client():
    from google import genai

    if not settings.gemini_api_key:
        raise SummaryError("GEMINI_API_KEY is not set")
    return genai.Client(api_key=settings.gemini_api_key)


def _format_transcript(transcript: dict) -> str:
    return "\n".join(
        f"[{s['id']} | {fmt_ts(s['start'])[:8]}] {s['text']}" for s in transcript["segments"]
    )


def _flash_fallbacks(client, exclude: str) -> list[str]:
    """Available 'flash' models, best first: newest version, stable before preview, non-lite first."""
    scored = []
    for m in client.models.list():
        name = (m.name or "").removeprefix("models/")
        actions = getattr(m, "supported_actions", None) or []
        if "flash" not in name or name == exclude or (actions and "generateContent" not in actions):
            continue
        if re.search(r"image|tts|audio|live|thinking|embedding", name):
            continue
        ver = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
        scored.append((float(ver.group(1)) if ver else 0.0,
                       "preview" not in name and "exp" not in name,
                       "lite" not in name,
                       name))
    scored.sort(reverse=True)
    return [s[3] for s in scored]


def _generate(client, model: str, prompt: str, system: str) -> MeetingSummary:
    from google.genai import errors, types

    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        response_schema=MeetingSummary,
        temperature=0.2,
    )
    delays = [10, 30, 60]
    for attempt in range(len(delays) + 1):
        try:
            resp = client.models.generate_content(model=model, contents=prompt, config=config)
            if isinstance(resp.parsed, MeetingSummary):
                return resp.parsed
            return MeetingSummary.model_validate_json(resp.text or "{}")
        except errors.APIError as exc:
            if exc.code in (429, 500, 503) and attempt < len(delays):
                log.warning("Gemini %s on %s, retrying in %ss", exc.code, model, delays[attempt])
                time.sleep(delays[attempt])
                continue
            raise
    raise SummaryError("unreachable")


def validate_citations(data: dict, n_segments: int) -> dict:
    """Drop citations to unknown segment ids; dedupe and sort (FR-04 AC3)."""
    def clean(ids: list[int]) -> list[int]:
        return sorted({i for i in ids if 0 <= i < n_segments})

    for key in ("key_points", "decisions", "action_items", "open_questions"):
        for item in data.get(key, []):
            item["segment_ids"] = clean(item.get("segment_ids", []))
    last = max(n_segments - 1, 0)
    chapters = []
    for ch in data.get("chapters", []):
        start = min(max(int(ch["start_segment_id"]), 0), last)
        end = min(max(int(ch["end_segment_id"]), start), last)
        chapters.append({**ch, "start_segment_id": start, "end_segment_id": end})
    chapters.sort(key=lambda c: c["start_segment_id"])
    data["chapters"] = chapters
    return data


def summarize(transcript: dict) -> dict:
    from google.genai import errors

    if not transcript["segments"]:
        raise SummaryError("The transcript is empty — nothing to summarise.")
    client = _client()
    lang = transcript.get("language") or "auto"
    system = SYSTEM.format(lang=lang)
    prompt = "Transcript:\n" + _format_transcript(transcript)

    models = [settings.gemini_model]
    used = None
    result = None
    last_exc: Exception | None = None
    i = 0
    while i < len(models):
        model = models[i]
        try:
            result = _generate(client, model, prompt, system)
            used = model
            break
        except errors.APIError as exc:
            last_exc = exc
            # Model missing/retired or out of free quota → try other flash models (FR-04 AC8).
            if exc.code in (404, 429) and i == 0:
                try:
                    fallbacks = [m for m in _flash_fallbacks(client, model) if m not in models]
                except Exception:
                    fallbacks = []
                log.warning("Gemini model %s failed (%s); trying %s", model, exc.code, fallbacks[:3])
                models.extend(fallbacks[:3])
            i += 1
    if result is None:
        raise SummaryError(f"Gemini request failed: {last_exc}")

    data = validate_citations(result.model_dump(), len(transcript["segments"]))
    return {"model": used, "language": lang, "created_at": now_iso(), **data}


def to_markdown(summary: dict, transcript: dict) -> str:
    segs = transcript["segments"]

    def cite(ids: list[int]) -> str:
        return " ".join(f"[#{i} {fmt_ts(segs[i]['start'])[:8]}]" for i in ids if i < len(segs))

    lines = [f"# {summary['title']}", "", summary["tldr"], ""]

    def section(title: str, items: list[dict]) -> None:
        if not items:
            return
        lines.extend([f"## {title}", ""])
        for it in items:
            lines.append(f"- {it['text']} {cite(it['segment_ids'])}".rstrip())
        lines.append("")

    section("Key points", summary["key_points"])
    section("Decisions", summary["decisions"])
    if summary["action_items"]:
        lines.extend(["## Action items", ""])
        for a in summary["action_items"]:
            extra = ", ".join(x for x in (a["owner"] and f"owner: {a['owner']}", a["due"] and f"due: {a['due']}") if x)
            lines.append(f"- [ ] {a['task']}{f' ({extra})' if extra else ''} {cite(a['segment_ids'])}".rstrip())
        lines.append("")
    section("Open questions", summary["open_questions"])
    if summary["chapters"]:
        lines.extend(["## Chapters", ""])
        for c in summary["chapters"]:
            s, e = c["start_segment_id"], c["end_segment_id"]
            lines.append(f"- **{fmt_ts(segs[s]['start'])[:8]} – {fmt_ts(segs[e]['end'])[:8]} {c['title']}**: "
                         f"{c['summary']} {cite([s])}")
        lines.append("")
    lines.append(f"_Generated by {summary['model']} on {summary['created_at']}. "
                 "Citations: [#segment-id hh:mm:ss] → transcript.txt / transcript.json._")
    return "\n".join(lines) + "\n"


def save(summary: dict, transcript: dict, folder: Path) -> None:
    (folder / "summary.md").write_text(to_markdown(summary, transcript), encoding="utf-8")
    write_json(folder / "summary.json", summary)
