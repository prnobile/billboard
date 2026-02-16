/**
 * A2UI (Agent-to-UI) protocol types — v1.0
 *
 * A2UI is the contract between the Billboard CLI/agent and the visualization
 * server. The MCP server uses these same types when communicating with the
 * existing Flask backend and when returning structuredContent to MCP clients.
 */

export type ChartType =
  | "bar"
  | "line"
  | "scatter"
  | "area"
  | "histogram"
  | "pie"
  | "icicle"
  | "heatmap";

export interface A2UIConfig {
  x_field?: string;
  y_field?: string;
  x_label?: string;
  y_label?: string;
  color?: string;
  color_field?: string;
  size_field?: string;
  label_field?: string;
  value_field?: string;
  title?: string;
  [key: string]: unknown;
}

export interface A2UIMetadata {
  title?: string;
  description?: string;
  [key: string]: unknown;
}

/** Payload sent to /execute — the Flask server runs the query and transforms data */
export interface A2UIPayload {
  version: "1.0";
  query: string;
  chart_type: ChartType;
  config?: A2UIConfig;
  metadata?: A2UIMetadata;
}

/** Response from /execute — same as payload with data array appended */
export interface A2UIResult extends A2UIPayload {
  data: Record<string, unknown>[];
}

/** Shape of a table from GET /tables */
export interface TableInfo {
  table_name: string;
  row_count: number;
  columns: string[];
  column_types: Record<string, string>;
  description?: string;
}

/** Raw query result from POST /query */
export interface QueryResult {
  columns: string[];
  rows: unknown[][];
  row_count: number;
}

/** Ingest result from POST /ingest */
export interface IngestResult {
  table_name: string;
  row_count: number;
  columns: string[];
  column_types: Record<string, string>;
}

/** Health check response from GET /health */
export interface HealthResult {
  status: string;
  database_connected: boolean;
  version?: string;
}

/**
 * Structured content returned by billboard_visualize and billboard_refresh_chart.
 * Placed in the MCP tool result's `structuredContent` field for the iframe to consume.
 */
export interface ChartStructuredContent {
  chart_type: ChartType;
  data: Record<string, unknown>[];
  config: A2UIConfig;
  metadata?: A2UIMetadata;
}

/**
 * Build an ASCII table fallback string from A2UI result data.
 * Used as the text content for hosts that don't support MCP App UI.
 */
export function buildAsciiTable(
  result: A2UIResult,
  maxRows = 10
): string {
  const { data, chart_type, metadata, config } = result;
  if (!data) {
    return `No data returned for ${chart_type} chart.`;
  }

  const title = metadata?.title ?? config?.title ?? `${chart_type} chart`;

  // Hierarchical data (icicle) comes as {name, children, value}, not an array
  if (!Array.isArray(data)) {
    const node = data as Record<string, unknown>;
    const childCount = Array.isArray(node.children) ? node.children.length : 0;
    return `${title}\nHierarchical data: root "${String(node.name ?? "Root")}" with ${childCount} top-level groups`;
  }

  if (data.length === 0) {
    return `No data returned for ${chart_type} chart.`;
  }

  const columns = Object.keys(data[0]);
  const rows = data.slice(0, maxRows);

  // Calculate column widths
  const widths = columns.map((col) =>
    Math.max(
      col.length,
      ...rows.map((row) => String(row[col] ?? "").length)
    )
  );

  const separator = widths.map((w) => "-".repeat(w + 2)).join("+");
  const header = columns
    .map((col, i) => ` ${col.padEnd(widths[i])} `)
    .join("|");

  const lines = [
    title,
    separator,
    header,
    separator,
    ...rows.map((row) =>
      columns.map((col, i) => ` ${String(row[col] ?? "").padEnd(widths[i])} `).join("|")
    ),
    separator,
  ];

  if (data.length > maxRows) {
    lines.push(`... ${data.length - maxRows} more rows not shown`);
  }

  return lines.join("\n");
}
