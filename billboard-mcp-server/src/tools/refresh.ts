/**
 * billboard_refresh_chart — app-only tool (callable from iframe, hidden from model).
 * Re-executes a chart query and returns updated data.
 *
 * Implemented in task billboard-fxt.1
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { BillboardClient } from "../billboard-client.js";
import { buildAsciiTable, ChartType } from "../a2ui.js";

const CHART_TYPES = [
  "bar",
  "line",
  "scatter",
  "area",
  "histogram",
  "pie",
  "icicle",
  "heatmap",
] as const;

export function registerRefreshTool(
  server: McpServer,
  client: BillboardClient
): void {
  // Note: In Phase 3, this will use registerAppTool() with visibility: ["app"]
  // from @modelcontextprotocol/ext-apps. For now it's registered as a standard
  // tool so the server compiles — the visibility metadata will be added in billboard-fxt.1.
  server.tool(
    "billboard_refresh_chart",
    "Re-execute a chart query and return updated data",
    {
      query: z.string().describe("SQL query to re-execute"),
      chart_type: z.enum(CHART_TYPES).describe("Chart type"),
      config: z.record(z.string(), z.unknown()).optional().describe("Chart config"),
    },
    async ({ query, chart_type, config }) => {
      const result = await client.execute({
        version: "1.0",
        query,
        chart_type: chart_type as ChartType,
        config: config as Record<string, unknown>,
      });

      return {
        content: [{ type: "text" as const, text: buildAsciiTable(result) }],
        structuredContent: {
          chart_type: result.chart_type,
          data: result.data,
          config: result.config ?? {},
          metadata: result.metadata ?? {},
        } as Record<string, unknown>,
      };
    }
  );
}
