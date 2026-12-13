import { BEHAVIORS, type BehaviorDurations } from "../types/dashboard";
import { BEHAVIOR_LABELS } from "../utils/behavior";
import { formatDuration } from "../utils/format";

interface BehaviorBarProps {
  durations: BehaviorDurations;
  className?: string;
}

export default function BehaviorBar({ durations, className }: BehaviorBarProps) {
  const total = BEHAVIORS.reduce((sum, behavior) => sum + durations[behavior], 0);

  return (
    <div
      className={["behavior-bar", className].filter(Boolean).join(" ")}
      role="img"
      aria-label={BEHAVIORS.map(
        (behavior) =>
          `${BEHAVIOR_LABELS[behavior]} ${formatDuration(durations[behavior])}`,
      ).join(", ")}
    >
      {BEHAVIORS.map((behavior) =>
        total > 0 ? (
          <span
            className={`behavior-bar__segment behavior-${behavior}`}
            key={behavior}
            style={{ width: `${(100 * durations[behavior]) / total}%` }}
            title={`${BEHAVIOR_LABELS[behavior]}: ${formatDuration(durations[behavior])}`}
            aria-hidden="true"
          />
        ) : null,
      )}
    </div>
  );
}
