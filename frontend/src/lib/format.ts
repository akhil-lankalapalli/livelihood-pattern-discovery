// Categorical palette for discovered groups: distinguishable, restrained, colour-blind aware ordering.
export const GROUP_COLORS = ["#0F766E", "#2F5DA8", "#B4691F", "#7A4FB5", "#B23A5B", "#5B7F2A", "#0E7490", "#8A6D1E"];
export const ACCENT = "#0F766E";
export const INK = "#14213D";
export const MUTED = "#5C677D";
export const GRID = "#E3E7EE";

export const pct = (x: number | null | undefined, d = 0) =>
  x === null || x === undefined || Number.isNaN(x) ? "–" : `${(x * 100).toFixed(d)}%`;
export const num = (x: number | null | undefined, d = 2) =>
  x === null || x === undefined || Number.isNaN(x) ? "–" : x.toFixed(d);
export const int = (x: number | null | undefined) =>
  x === null || x === undefined ? "–" : Math.round(x).toLocaleString("en-IN");

export const groupColor = (g: number) => (g < 0 ? "#B8C0CC" : GROUP_COLORS[g % GROUP_COLORS.length]);
export const groupLabel = (g: number) => `G${g + 1}`;

export const baseChart = {
  textStyle: { fontFamily: "Inter, system-ui, sans-serif", color: "#33415C" },
  grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
  tooltip: {
    backgroundColor: "#14213D", borderWidth: 0, padding: [8, 10],
    textStyle: { color: "#fff", fontSize: 12, fontFamily: "Inter" },
  },
};
