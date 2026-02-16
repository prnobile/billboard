/**
 * billboard_ingest — ingest a CSV, JSON, or Parquet file/URL into DuckDB.
 * Text-only tool (no UI resource).
 *
 * Implemented in task billboard-3zi.5
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { BillboardClient } from "../billboard-client.js";

export function registerIngestTool(
  server: McpServer,
  client: BillboardClient
): void {
  server.tool(
    "billboard_ingest",
    "Ingest a CSV, JSON, or Parquet file into the local database",
    {
      source: z
        .string()
        .describe("File path or URL to ingest"),
      table_name: z
        .string()
        .describe("Name of the table to create"),
      description: z
        .string()
        .describe("Human-readable description of the dataset"),
    },
    async ({ source, table_name, description }) => {
      const result = await client.ingest(source, table_name, description);
      const cols = result.columns.join(", ");
      return {
        content: [
          {
            type: "text" as const,
            text: `Ingested ${result.row_count.toLocaleString()} rows into table "${result.table_name}". Columns: ${cols}.`,
          },
        ],
      };
    }
  );
}
