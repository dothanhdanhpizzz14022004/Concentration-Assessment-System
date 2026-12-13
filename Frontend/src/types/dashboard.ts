export const BEHAVIORS = ["focus", "head_down", "phone", "look_away"] as const;

export type Behavior = (typeof BEHAVIORS)[number];
export type BehaviorDurations = Record<Behavior, number>;
export type BehaviorCounts = Record<Behavior, number>;
export type ConnectionState = "connecting" | "connected" | "reconnecting" | "error";

export interface SessionSnapshot {
  id: number;
  name: string;
  status: "running" | "ended";
  duration: number;
  created: string;
  video_name: string | null;
  video_url: string | null;
  attendance_count: number;
}

export interface SnapshotStudent {
  session_id: number;
  key: string;
  seat: string;
  person_id: string | null;
  id_conf: number | null;
  name: string | null;
  seen_s: number;
  focus_s: number;
  head_down_s: number;
  phone_s: number;
  look_away_s: number;
  focus_pct: number | null;
  enough: boolean;
  face_url: string | null;
  detail_url: string;
}

export interface DashboardSnapshot {
  session: SessionSnapshot;
  students: SnapshotStudent[];
  recognized: number;
  avg_focus: number | null;
  behavior_seconds: BehaviorDurations;
}

export interface StudentDetail {
  session: Pick<
    SessionSnapshot,
    "id" | "name" | "status" | "duration" | "created" | "video_name"
  >;
  student: Pick<
    SnapshotStudent,
    "session_id" | "key" | "seat" | "person_id" | "id_conf" | "name"
  >;
  face_url: string | null;
  seen_seconds: number;
  behavior_counts: BehaviorCounts;
  behavior_seconds: BehaviorDurations;
  distraction_count: number;
  distraction_seconds: number;
  focus_pct: number | null;
  enough_data: boolean;
  formula: string;
  segments: BehaviorSegment[];
}

export interface BehaviorSegment {
  behavior: Behavior;
  start: number;
  end: number;
  seconds: number;
}

export interface AttendanceRecord {
  person_id: string;
  name: string | null;
  checked_at: string;
  confidence: number;
}

export interface AttendanceResponse {
  attendance: AttendanceRecord[];
}

export interface RegistrationResponse {
  ok: boolean;
  person_id: string;
  name: string;
  face_url: string;
  images_used: number;
}

export type AttendanceResult =
  | {
      matched: false;
      message: string;
      confidence: number;
    }
  | {
      matched: true;
      already_present: boolean;
      person_id: string;
      name: string;
      confidence: number;
      face_url: string;
    };
