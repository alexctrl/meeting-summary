# Product — Meeting Summary

## Problem

Meeting recordings are long and hard to search. People need to know *what was
decided* without re-watching an hour of video, and they need to trust the
summary — so every claim should be traceable back to the exact moment it was
said.

## Solution in one sentence

A local desktop-style web app: drop in a meeting video, get a timestamped
transcript and an AI summary whose every point links to transcript lines, which
in turn link to the moment in the video.

## The traceability chain (core value)

```
Summary item ──cites──▶ Transcript segment(s) ──timestamp──▶ Video position
```

- Clicking a citation in the summary jumps to the transcript segment.
- Clicking a transcript segment seeks the video to when it was spoken.
- While the video plays, the transcript highlights what is being said.

## Users

- A single user on their own computer (no accounts, no server deployment).
- Meetings in any language Whisper supports; summary in the meeting's language.

## Principles

1. **Free to run.** Only free tools: local Whisper for speech-to-text, Gemini's
   free tier for summarisation.
2. **Local first.** Video, audio and transcript never leave the machine. Only
   the transcript *text* is sent to Gemini to summarise.
3. **One click.** A single launcher starts everything; closing the page stops
   everything.
4. **Plain outputs.** Everything is saved as ordinary files (WAV, TXT, SRT,
   JSON, Markdown) the user can take elsewhere.

## Out of scope (for now)

- Speaker diarisation (who said what).
- Live / real-time transcription.
- Multi-user, authentication, cloud hosting.
- Editing the transcript in the UI.
- Translation of the transcript into another language.
