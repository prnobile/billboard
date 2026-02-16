/**
 * billboard_visualize — primary MCP tool.
 * Creates a data visualization from a SQL query against local DuckDB data.
 *
 * Implemented in task billboard-29k.3
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import {
  registerAppTool,
  RESOURCE_MIME_TYPE,
} from "@modelcontextprotocol/ext-apps/server";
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

export function registerVisualizeTool(
  server: McpServer,
  client: BillboardClient
): void {
  registerAppTool(
    server,
    "billboard_visualize",
    {
      description: "Create a data visualization from a SQL query against local DuckDB data",
      inputSchema: {
        chart_type: z
          .enum(CHART_TYPES)
          .describe("Type of chart to render"),
        query: z.string().describe("SQL query against ingested tables"),
        title: z.string().optional().describe("Chart title"),
        config: z
          .record(z.string(), z.unknown())
          .optional()
          .describe("Chart config (x_field, y_field, color, etc.)"),
      },
      _meta: {
        ui: { resourceUri: "ui://billboard/chart" },
      },
    },
    async ({ chart_type, query, title, config }) => {
      const result = await client.execute({
        version: "1.0",
        query,
        chart_type: chart_type as ChartType,
        config: { title, ...(config as Record<string, unknown>) },
        metadata: { title },
      });

      return {
        content: [
          {
            type: "text" as const,
            text: buildAsciiTable(result),
          },
        ],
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
