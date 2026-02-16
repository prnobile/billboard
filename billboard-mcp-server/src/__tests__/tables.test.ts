/**
 * Tests for billboard_list_tables tool handler.
 *
 * Verifies that the tool:
 * 1. Returns empty message when no tables exist
 * 2. Returns formatted table list in text content
 * 3. Returns structuredContent with full TableInfo[]
 * 4. Propagates BillboardClientError from listTables()
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { registerListTablesTool } from "../tools/tables.js";
import { BillboardClient } from "../billboard-client.js";
import type { TableInfo } from "../a2ui.js";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function createMockClient(
  listTablesFn: () => Promise<TableInfo[]>
): BillboardClient {
  const client = new BillboardClient("http://localhost:11824");
  client.listTables = listTablesFn;
  return client;
}

function extractToolHandler(
  server: McpServer
): (args: Record<string, unknown>) => Promise<unknown> {
  let handler: ((args: Record<string, unknown>) => Promise<unknown>) | null =
    null;

  const origTool = server.tool.bind(server);
  const origRegisterTool = server.registerTool.bind(server);

  server.tool = ((...args: unknown[]) => {
    if (args.length === 4 && typeof args[3] === "function") {
      handler = args[3] as (args: Record<string, unknown>) => Promise<unknown>;
    }
    return origTool(...(args as Parameters<typeof origTool>));
  }) as typeof server.tool;

  server.registerTool = ((...args: unknown[]) => {
    if (args.length === 3 && typeof args[2] === "function") {
      handler = args[2] as (args: Record<string, unknown>) => Promise<unknown>;
    }
    return (origRegisterTool as (...a: unknown[]) => unknown)(...args);
  }) as typeof server.registerTool;

  return (toolArgs: Record<string, unknown>) => {
    if (!handler) throw new Error("Tool handler not captured");
    return handler(toolArgs) as Promise<unknown>;
  };
}

function makeTable(overrides?: Partial<TableInfo>): TableInfo {
  return {
    table_name: "sales",
    row_count: 1000,
    columns: ["region", "amount"],
    column_types: { region: "VARCHAR", amount: "DOUBLE" },
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("billboard_list_tables tool", () => {
  it("returns empty message when no tables exist", async () => {
    const client = createMockClient(async () => []);
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerListTablesTool(server, client);

    const result = (await callHandler({})) as {
      content: Array<{ type: string; text: string }>;
      structuredContent: Record<string, unknown>;
    };

    expect(result.content[0].type).toBe("text");
    expect(result.content[0].text).toContain("No tables found");
    expect(result.structuredContent.tables).toEqual([]);
  });

  it("returns text list of tables with row counts and columns", async () => {
    const tables = [
      makeTable({ table_name: "sales", row_count: 1000, columns: ["region", "amount"] }),
      makeTable({ table_name: "customers", row_count: 250, columns: ["id", "name", "email"] }),
    ];
    const client = createMockClient(async () => tables);
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerListTablesTool(server, client);

    const result = (await callHandler({})) as {
      content: Array<{ type: string; text: string }>;
    };

    const text = result.content[0].text;
    expect(text).toContain("sales");
    expect(text).toContain("1,000");
    expect(text).toContain("region");
    expect(text).toContain("customers");
    expect(text).toContain("250");
    expect(text).toContain("email");
  });

  it("returns structuredContent with full tables array", async () => {
    const tables = [makeTable(), makeTable({ table_name: "logs", row_count: 5000 })];
    const client = createMockClient(async () => tables);
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerListTablesTool(server, client);

    const result = (await callHandler({})) as {
      structuredContent: { tables: TableInfo[] };
    };

    expect(result.structuredContent.tables).toHaveLength(2);
    expect(result.structuredContent.tables[0].table_name).toBe("sales");
    expect(result.structuredContent.tables[1].table_name).toBe("logs");
  });

  it("propagates BillboardClientError from listTables()", async () => {
    const { BillboardClientError } = await import("../billboard-client.js");

    const client = createMockClient(async () => {
      throw new BillboardClientError("Database not connected", 503);
    });

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerListTablesTool(server, client);

    await expect(callHandler({})).rejects.toThrow(BillboardClientError);
  });

  it("includes column_types in structuredContent", async () => {
    const tables = [
      makeTable({
        table_name: "metrics",
        columns: ["ts", "value"],
        column_types: { ts: "TIMESTAMP", value: "DOUBLE" },
      }),
    ];
    const client = createMockClient(async () => tables);
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerListTablesTool(server, client);

    const result = (await callHandler({})) as {
      structuredContent: { tables: TableInfo[] };
    };

    expect(result.structuredContent.tables[0].column_types).toEqual({
      ts: "TIMESTAMP",
      value: "DOUBLE",
    });
  });
});
