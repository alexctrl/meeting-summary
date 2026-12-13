// Mirrors specs/contracts.md — keep in sync.

export type MeetingStatus = "queued" | "processing" | "done" | "error";
export type MeetingStage = "extracting_audio" | "preparing_video" | "transcribing" | "summarizing" | null;
export type SummaryStatus = "none" | "pending" | "running" | "done" | "skipped" | "error";

export interface Meeting {
  id: string;
  title: string;
  original_filename: string;
  source_file: string;
  playback_file: string | null;
  created_at: string;
  status: MeetingStatus;
  stage: MeetingStage;
  progress: number;
  error: string | null;
  duration: number | null;
  language: string | null;
  summary_status: SummaryStatus;
  summary_error: string | null;
  files: string[];
}

export interface Word {
  start: number;
  end: number;
  word: string;
  probability: number;
}

export interface Segment {
  id: number;
  start: number;
  end: number;
  text: string;
  words: Word[];
}

export interface Transcript {
  language: string;
  language_probability: number;
  duration: number;
  model: string;
  created_at: string;
  segments: Segment[];
}

export interface SummaryItem {
  text: string;
  segment_ids: number[];
}

export interface ActionItem {
  task: string;
  owner: string;
  due: string;
  segment_ids: number[];
}

export interface Chapter {
  title: string;
  summary: string;
  start_segment_id: number;
  end_segment_id: number;
}

export interface Summary {
  model: string;
  language: string;
  created_at: string;
  title: string;
  tldr: string;
  key_points: SummaryItem[];
  decisions: SummaryItem[];
  action_items: ActionItem[];
  open_questions: SummaryItem[];
  chapters: Chapter[];
}

export interface Settings {
  gemini_configured: boolean;
  gemini_model: string;
  whisper_model: string;
  whisper_device: string;
  language: string | null;
}
