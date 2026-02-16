/**
 * Tests for billboard_query tool handler.
 *
 * Verifies that the tool:
 * 1. Passes the SQL to BillboardClient.query()
 * 2. Returns an ASCII table fallback in text content (max 20 rows shown)
 * 3. Returns structuredContent with columns, rows, row_count
 * 4. Truncates display rows and shows a "more rows" suffix
 * 5. Propagates BillboardClientError from query()
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { registerQueryTool } from "../tools/query.js";
import { BillboardClient } from "../billboard-client.js";
import type { QueryResult } from "../a2ui.js";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function createMockClient(
  queryFn: (sql: string) => Promise<QueryResult>
): BillboardClient {
  const client = new BillboardClient("http://localhost:11824");
  client.query = queryFn;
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

function makeQueryResult(overrides?: Partial<QueryResult>): QueryResult {
  return {
    columns: ["region", "total"],
    rows: [["East", 1200], ["West", 800]],
    row_count: 2,
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("billboard_query tool", () => {
  it("passes SQL to BillboardClient.query()", async () => {
    let capturedSql: string | null = null;

    const client = createMockClient(async (sql) => {
      capturedSql = sql;
      return makeQueryResult();
    });

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    await callHandler({ sql: "SELECT region, SUM(sales) as total FROM data GROUP BY region" });

    expect(capturedSql).toBe("SELECT region, SUM(sales) as total FROM data GROUP BY region");
  });

  it("returns ASCII table with column headers in text content", async () => {
    const client = createMockClient(async () => makeQueryResult());
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    const result = (await callHandler({ sql: "SELECT * FROM data" })) as {
      content: Array<{ type: string; text: string }>;
    };

    const text = result.content[0].text;
    expect(text).toContain("region");
    expect(text).toContain("total");
    expect(text).toContain("East");
    expect(text).toContain("1200");
  });

  it("returns structuredContent with columns, rows, and row_count", async () => {
    const client = createMockClient(async () => makeQueryResult());
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    const result = (await callHandler({ sql: "SELECT * FROM data" })) as {
      structuredContent: QueryResult;
    };

    expect(result.structuredContent.columns).toEqual(["region", "total"]);
    expect(result.structuredContent.rows).toHaveLength(2);
    expect(result.structuredContent.row_count).toBe(2);
  });

  it("shows only 20 rows in text but returns all rows in structuredContent", async () => {
    const manyRows = Array.from({ length: 25 }, (_, i) => [`row${i}`, i * 10]);
    const client = createMockClient(async () =>
      makeQueryResult({ rows: manyRows, row_count: 25 })
    );

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    const result = (await callHandler({ sql: "SELECT * FROM data" })) as {
      content: Array<{ text: string }>;
      structuredContent: QueryResult;
    };

    // Text shows truncation notice
    expect(result.content[0].text).toContain("5 more rows not shown");
    // structuredContent has all 25 rows
    expect(result.structuredContent.rows).toHaveLength(25);
    expect(result.structuredContent.row_count).toBe(25);
  });

  it("shows no truncation notice when rows <= 20", async () => {
    const client = createMockClient(async () => makeQueryResult({ row_count: 2 }));
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    const result = (await callHandler({ sql: "SELECT * FROM data" })) as {
      content: Array<{ text: string }>;
    };

    expect(result.content[0].text).not.toContain("more rows");
  });

  it("propagates BillboardClientError from query()", async () => {
    const { BillboardClientError } = await import("../billboard-client.js");

    const client = createMockClient(async () => {
      throw new BillboardClientError("SQL syntax error near 'SELEC'", 400);
    });

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    await expect(
      callHandler({ sql: "SELEC * FROM data" })
    ).rejects.toThrow(BillboardClientError);
  });

  it("handles NULL values in rows", async () => {
    const client = createMockClient(async () =>
      makeQueryResult({
        rows: [["East", null], [null, 500]],
        row_count: 2,
      })
    );

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    const result = (await callHandler({ sql: "SELECT * FROM data" })) as {
      content: Array<{ text: string }>;
    };

    // NULL is rendered as empty string in ASCII table (val ?? "" pattern)
    // Verify the table renders without crashing and still contains non-null values
    expect(result.content[0].text).toContain("East");
    expect(result.content[0].text).toContain("500");
  });

  it("handles empty result set", async () => {
    const client = createMockClient(async () =>
      makeQueryResult({ rows: [], row_count: 0 })
    );

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerQueryTool(server, client);

    const result = (await callHandler({ sql: "SELECT * FROM empty" })) as {
      structuredContent: QueryResult;
    };

    expect(result.structuredContent.rows).toHaveLength(0);
    expect(result.structuredContent.row_count).toBe(0);
  });
});
