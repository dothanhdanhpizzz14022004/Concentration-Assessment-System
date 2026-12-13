export function formatDuration(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}

export function formatPercent(value: number | null): string {
  return value == null ? "–" : `${value.toFixed(1)}%`;
}
