import BehaviorBar from "./BehaviorBar";
import type { BehaviorDurations } from "../types/dashboard";
import { BEHAVIORS } from "../types/dashboard";
import { BEHAVIOR_LABELS } from "../utils/behavior";

interface BehaviorDistributionProps {
  durations: BehaviorDurations;
}

export default function BehaviorDistribution({ durations }: BehaviorDistributionProps) {
  return (
    <section className="panel">
      <h2>Phân bố hành vi cả lớp</h2>
      <BehaviorBar durations={durations} className="class-behavior-bar" />
      <ul className="behavior-legend" aria-label="Chú giải hành vi">
        {BEHAVIORS.map((behavior) => (
          <li key={behavior}>
            <span className={`legend-swatch behavior-${behavior}`} aria-hidden="true" />
            {BEHAVIOR_LABELS[behavior]}
          </li>
        ))}
      </ul>
    </section>
  );
}
