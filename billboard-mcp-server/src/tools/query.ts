/**
 * billboard_query — execute raw SQL and return tabular results.
 *
 * Implemented in task billboard-3zi.4
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { registerAppTool } from "@modelcontextprotocol/ext-apps/server";
import { BillboardClient } from "../billboard-client.js";

export function registerQueryTool(
  server: McpServer,
  client: BillboardClient
): void {
  registerAppTool(
    server,
    "billboard_query",
    {
      description: "Execute a SQL query and return results",
      inputSchema: {
        sql: z.string().describe("SQL query to execute against the local database"),
      },
      _meta: {
        ui: { resourceUri: "ui://billboard/data-view" },
      },
    },
    async ({ sql }) => {
      const result = await client.query(sql);
      const { columns, rows, row_count } = result;

      // Build ASCII table fallback
      const MAX_DISPLAY = 20;
      const displayRows = rows.slice(0, MAX_DISPLAY);

      const widths = columns.map((col, i) =>
        Math.max(col.length, ...displayRows.map((r) => String(r[i] ?? "").length))
      );

      const sep = widths.map((w) => "-".repeat(w + 2)).join("+");
      const header = columns
        .map((col, i) => ` ${col.padEnd(widths[i])} `)
        .join("|");
      const dataLines = displayRows.map((row) =>
        row.map((val, i) => ` ${String(val ?? "").padEnd(widths[i])} `).join("|")
      );

      const text = [sep, header, sep, ...dataLines, sep].join("\n");
      const suffix =
        row_count > MAX_DISPLAY
          ? `\n... ${row_count - MAX_DISPLAY} more rows not shown`
          : "";

      return {
        content: [{ type: "text" as const, text: text + suffix }],
        structuredContent: result as unknown as Record<string, unknown>,
      };
    }
  );
}
