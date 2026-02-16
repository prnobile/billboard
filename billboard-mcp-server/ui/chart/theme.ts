/**
 * Theme utilities — reads MCP host CSS variables and builds a Vega-Lite theme config.
 * Falls back to Billboard's dark theme values when CSS vars aren't available.
 */

export interface ThemeConfig {
  background: string;
  textColor: string;
  gridColor: string;
  accentColor: string;
}

function cssVar(name: string, fallback: string): string {
  if (typeof document === "undefined") return fallback;
  const val = getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim();
  return val || fallback;
}

export function getTheme(): ThemeConfig {
  return {
    background: cssVar("--color-background-primary", "#0f172a"),
    textColor: cssVar("--color-text-primary", "#e2e8f0"),
    gridColor: cssVar("--color-border", "#334155"),
    accentColor: cssVar("--color-accent", "#0ea5e9"),
  };
}

/** Build the Vega-Lite config object for the current theme */
export function buildVegaTheme(theme: ThemeConfig) {
  return {
    background: theme.background,
    axis: {
      domainColor: theme.gridColor,
      gridColor: theme.gridColor,
      tickColor: theme.gridColor,
      labelColor: theme.textColor,
      titleColor: theme.textColor,
    },
    legend: {
      labelColor: theme.textColor,
      titleColor: theme.textColor,
    },
    title: {
      color: theme.textColor,
    },
    mark: {
      color: theme.accentColor,
    },
    view: {
      stroke: "transparent",
    },
  };
}
