/**
 * billboard_list_tables — list all tables and their schemas.
 *
 * Implemented in task billboard-3zi.3
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { registerAppTool } from "@modelcontextprotocol/ext-apps/server";
import { BillboardClient } from "../billboard-client.js";

export function registerListTablesTool(
  server: McpServer,
  client: BillboardClient
): void {
  registerAppTool(
    server,
    "billboard_list_tables",
    {
      description: "List all tables and their schemas in the local database",
      inputSchema: {},
      _meta: {
        ui: { resourceUri: "ui://billboard/table-browser" },
      },
    },
    async () => {
      const tables = await client.listTables();

      if (tables.length === 0) {
        return {
          content: [
            {
              type: "text" as const,
              text: "No tables found. Use billboard_ingest to load data.",
            },
          ],
          structuredContent: { tables: [] } as Record<string, unknown>,
        };
      }

      const lines = tables.map(
        (t) =>
          `${t.table_name} (${t.row_count.toLocaleString()} rows): ${t.columns.join(", ")}`
      );

      return {
        content: [{ type: "text" as const, text: lines.join("\n") }],
        structuredContent: { tables } as Record<string, unknown>,
      };
    }
  );
}
