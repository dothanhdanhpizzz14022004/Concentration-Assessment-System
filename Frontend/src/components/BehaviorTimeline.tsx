import type { BehaviorSegment } from "../types/dashboard";
import { BEHAVIORS } from "../types/dashboard";
import { BEHAVIOR_LABELS, TIMELINE_LEVELS } from "../utils/behavior";
import { formatDuration } from "../utils/format";

interface BehaviorTimelineProps {
  segments: BehaviorSegment[];
  duration: number;
}

const chartWidth = 720;
const chartHeight = 280;
const left = 112;
const right = 18;
const top = 18;
const bottom = 42;
const plotWidth = chartWidth - left - right;
const plotHeight = chartHeight - top - bottom;

export default function BehaviorTimeline({ segments, duration }: BehaviorTimelineProps) {
  const maxTime = Math.max(duration, 1);
  const x = (time: number) => left + (plotWidth * time) / maxTime;
  const y = (level: number) => top + (plotHeight * (4 - level)) / 3;
  const ticks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div className="chart-wrap">
      <svg
        className="behavior-chart"
        viewBox={`0 0 ${chartWidth} ${chartHeight}`}
        role="img"
        aria-label="Biểu đồ hành vi theo thời gian"
      >
        {BEHAVIORS.map((behavior) => (
          <g key={behavior}>
            <line className="chart-axis" x1={left} y1={y(TIMELINE_LEVELS[behavior])} x2={chartWidth - right} y2={y(TIMELINE_LEVELS[behavior])} />
            <text className="chart-label" x={left - 8} y={y(TIMELINE_LEVELS[behavior]) + 4} textAnchor="end">
              {behavior === "head_down" ? "Cúi đầu" : BEHAVIOR_LABELS[behavior]}
            </text>
          </g>
        ))}
        {ticks.map((tick) => (
          <g key={tick}>
            <line className="chart-axis" x1={x(maxTime * tick)} y1={top} x2={x(maxTime * tick)} y2={chartHeight - bottom} />
            <text className="chart-label" x={x(maxTime * tick)} y={chartHeight - 18} textAnchor="middle">
              {formatDuration(maxTime * tick)}
            </text>
          </g>
        ))}
        {segments.map((segment, index) => {
          const level = TIMELINE_LEVELS[segment.behavior];
          return (
            <g key={`${segment.start}-${segment.end}-${index}`}>
              <line
                className={`chart-line behavior-stroke-${segment.behavior}`}
                x1={x(segment.start)}
                y1={y(level)}
                x2={x(segment.end)}
                y2={y(level)}
              />
              <circle className={`chart-dot behavior-fill-${segment.behavior}`} cx={x(segment.start)} cy={y(level)} r="4" />
              <circle className={`chart-dot behavior-fill-${segment.behavior}`} cx={x(segment.end)} cy={y(level)} r="4" />
            </g>
          );
        })}
      </svg>
    </div>
  );
}
