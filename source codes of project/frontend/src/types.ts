export type Mode = 'timing_aware' | 'instant_full';

export type Rule = {
  id: string;
  title: string;
  summary: string;
  detail: string;
  penalty: string;
  animation: string;
  steps: { title: string; text: string }[];
  url: string;
  icon: string;
};

export type Team = {
  id: string;
  name: string;
  short: string;
  code: string;
  color: string;
  logo: string;
};

export type Clip = {
  video_id: string;
  title: string;
  subtitle: string;
  series: string;
  period: number | null;
  duration: number;
  poster: string;
  url?: string;
  available: boolean;
  event_count: number;
  teams: Team[];
  record_url: string;
  source_url: string;
  rule_system?: string;
  source_filename?: string;
  width?: number;
  height?: number;
};

export type Explanation = {
  headline: string;
  general_rule: string;
  consequence: string | null;
  rule_id: string;
  rule_title: string;
  animation: string;
  steps: { title: string; text: string }[];
  source_label: string;
};

export type Facts = {
  player?: string;
  team?: string;
  shooter?: string;
  free_throws?: number | null;
  penalty?: string;
  resume_time?: number;
  next_possession?: string;
  record_text?: string;
  commentary?: string;
  signal_label?: string;
  signal_clip?: string;
  rule_confidence?: number;
  rule_evidence?: string;
  rule_source?: string;
};

export type EventItem = {
  event_id: string;
  video_id: string;
  start_time: number;
  end_time: number;
  gesture_type: string;
  status: string;
  title: string;
  description: string;
  game_clock: string | null;
  period: number | null;
  rule_id: string;
  facts: Facts;
  explanation: Explanation;
  evidence: string[];
  record_url?: string;
  evidence_image?: string;
  source?: string;
};

export type Phase = { start_time: number; end_time: number; phase: string };
export type ClockPoint = { time: number; clock_seconds: number | null; period: number };

export type Referee = {
  track_id: number;
  bbox: number[];
  keypoints: number[][];
  gesture: string;
  label: string;
  score?: number;
  image?: string;
  contour?: number[][];
  call_moment?: boolean;
};

export type GestureFrame = { time: number; referees: Referee[] };

export type GestureEpisode = {
  start_time: number;
  end_time: number;
  label: string;
  gesture: string;
  track_id: number;
  image?: string;
  call_moment?: boolean;
  signal_type?: string;
  frame_time?: number;
  outlined_image?: string;
  source_width?: number;
  source_height?: number;
  description?: string;
  hand_pose?: {status:string;image?:string;confidence?:number;handedness?:string;landmark_count?:number;frame_time?:number};
};

export type GestureData = {
  fps: number;
  frames: GestureFrame[];
  episodes: GestureEpisode[];
};

export type TrackedPerson = {
  person_id: string;
  bbox: [number, number, number, number];
  contour: [number, number][];
  confidence: number;
  quality: number;
  track_age: number;
  shot: number;
  role?: string;
  role_source?: string;
  event_ids?: string[];
};

export type PersonFrame = { time: number; shot: number; persons: TrackedPerson[] };

export type PersonData = {
  video_id: string;
  duration: number;
  sample_fps: number;
  sample_stride: number;
  review_version: number;
  engine: string;
  width: number;
  height: number;
  frames: PersonFrame[];
};

export type Answer = {
  event_id: string | null;
  text: string;
  intent: string;
  needs_event_selection: boolean;
  candidates: EventItem[];
  animation?: string;
  sources: { label: string; url: string }[];
  suggestions: string[];
};

export const fmt = (time: number) => {
  const bounded = Math.max(0, time);
  return `${Math.floor(bounded / 60).toString().padStart(2, '0')}:${Math.floor(bounded % 60).toString().padStart(2, '0')}`;
};

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return response.json();
}
