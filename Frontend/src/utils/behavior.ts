import type { Behavior, BehaviorDurations } from "../types/dashboard";

export const BEHAVIOR_LABELS: Record<Behavior, string> = {
  focus: "Tập trung",
  head_down: "Cúi/gục đầu",
  phone: "Dùng điện thoại",
  look_away: "Nhìn chỗ khác",
};

export const TIMELINE_LEVELS: Record<Behavior, number> = {
  focus: 4,
  head_down: 3,
  phone: 2,
  look_away: 1,
};

export function totalBehaviorSeconds(durations: BehaviorDurations): number {
  return Object.values(durations).reduce((total, seconds) => total + seconds, 0);
}
