/**
 * Tests for billboard_visualize tool handler.
 *
 * Verifies that the tool:
 * 1. Builds the correct A2UI payload from tool inputs
 * 2. Returns both text fallback (ASCII table) and structuredContent
 * 3. Handles errors from BillboardClient
 * 4. Handles optional title and config parameters
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { registerVisualizeTool } from "../tools/visualize.js";
import { BillboardClient } from "../billboard-client.js";
import type { A2UIPayload, A2UIResult } from "../a2ui.js";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Creates a BillboardClient with a mocked execute() method. */
function createMockClient(
  executeFn: (payload: A2UIPayload) => Promise<A2UIResult>
): BillboardClient {
  const client = new BillboardClient("http://localhost:11824");
  client.execute = executeFn;
  return client;
}

/** Extracts the registered tool handler from an McpServer. */
function extractToolHandler(
  server: McpServer
): (args: Record<string, unknown>) => Promise<unknown> {
  // McpServer stores tool handlers internally. We intercept by
  // monkey-patching server.tool() to capture the callback.
  let handler: ((args: Record<string, unknown>) => Promise<unknown>) | null =
    null;

  const origTool = server.tool.bind(server);
  const origRegisterTool = server.registerTool.bind(server);

  // Intercept both server.tool() and server.registerTool()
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
    if (!handler) {
      throw new Error("Tool handler was not captured — registration failed");
    }
    // The MCP SDK passes the parsed args as the first argument
    return handler(toolArgs) as Promise<unknown>;
  };
}

/** Standard A2UI result for testing. */
function makeA2UIResult(overrides?: Partial<A2UIResult>): A2UIResult {
  return {
    version: "1.0",
    query: "SELECT region, SUM(sales) as total FROM data GROUP BY region",
    chart_type: "bar",
    config: { x_field: "region", y_field: "total", title: "Sales by Region" },
    metadata: { title: "Sales by Region" },
    data: [
      { region: "East", total: 1200 },
      { region: "West", total: 800 },
      { region: "North", total: 600 },
    ],
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("billboard_visualize tool", () => {
  it("sends correct A2UI payload to client.execute()", async () => {
    let capturedPayload: A2UIPayload | null = null;

    const client = createMockClient(async (payload) => {
      capturedPayload = payload;
      return makeA2UIResult();
    });

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerVisualizeTool(server, client);

    await callHandler({
      chart_type: "bar",
      query: "SELECT region, SUM(sales) as total FROM data GROUP BY region",
      title: "Sales by Region",
      config: { x_field: "region", y_field: "total" },
    });

    expect(capturedPayload).not.toBeNull();
    expect(capturedPayload!.version).toBe("1.0");
    expect(capturedPayload!.chart_type).toBe("bar");
    expect(capturedPayload!.query).toBe(
      "SELECT region, SUM(sales) as total FROM data GROUP BY region"
    );
    expect(capturedPayload!.config?.title).toBe("Sales by Region");
    expect(capturedPayload!.config?.x_field).toBe("region");
    expect(capturedPayload!.config?.y_field).toBe("total");
    expect(capturedPayload!.metadata?.title).toBe("Sales by Region");
  });

  it("returns text content with ASCII table fallback", async () => {
    const client = createMockClient(async () => makeA2UIResult());

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerVisualizeTool(server, client);

    const result = (await callHandler({
      chart_type: "bar",
      query: "SELECT region, SUM(sales) as total FROM data GROUP BY region",
    })) as { content: Array<{ type: string; text: string }> };

    expect(result.content).toHaveLength(1);
    expect(result.content[0].type).toBe("text");
    // ASCII table should contain the title and data
    expect(result.content[0].text).toContain("Sales by Region");
    expect(result.content[0].text).toContain("East");
    expect(result.content[0].text).toContain("1200");
  });

  it("returns structuredContent with chart_type, data, config, metadata", async () => {
    const client = createMockClient(async () => makeA2UIResult());

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerVisualizeTool(server, client);

    const result = (await callHandler({
      chart_type: "bar",
      query: "SELECT region, SUM(sales) as total FROM data GROUP BY region",
    })) as { structuredContent: Record<string, unknown> };

    expect(result.structuredContent).toBeDefined();
    expect(result.structuredContent.chart_type).toBe("bar");
    expect(result.structuredContent.data).toHaveLength(3);
    expect(result.structuredContent.config).toEqual({
      x_field: "region",
      y_field: "total",
      title: "Sales by Region",
    });
    expect(result.structuredContent.metadata).toEqual({
      title: "Sales by Region",
    });
  });

  it("works without optional title and config", async () => {
    let capturedPayload: A2UIPayload | null = null;

    const client = createMockClient(async (payload) => {
      capturedPayload = payload;
      return makeA2UIResult({
        config: { title: undefined },
        metadata: { title: undefined },
      });
    });

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerVisualizeTool(server, client);

    await callHandler({
      chart_type: "line",
      query: "SELECT date, value FROM timeseries",
    });

    expect(capturedPayload).not.toBeNull();
    expect(capturedPayload!.chart_type).toBe("line");
    expect(capturedPayload!.config?.title).toBeUndefined();
    expect(capturedPayload!.metadata?.title).toBeUndefined();
  });

  it("propagates BillboardClientError from execute()", async () => {
    const { BillboardClientError } = await import("../billboard-client.js");

    const client = createMockClient(async () => {
      throw new BillboardClientError("Query execution error: syntax error", 400);
    });

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerVisualizeTool(server, client);

    await expect(
      callHandler({
        chart_type: "bar",
        query: "SELEC BAD SYNTAX",
      })
    ).rejects.toThrow(BillboardClientError);
  });

  it("handles empty data in structuredContent", async () => {
    const client = createMockClient(async () =>
      makeA2UIResult({ data: [] })
    );

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerVisualizeTool(server, client);

    const result = (await callHandler({
      chart_type: "pie",
      query: "SELECT category, count FROM empty_table",
    })) as {
      content: Array<{ type: string; text: string }>;
      structuredContent: Record<string, unknown>;
    };

    // Text fallback should indicate no data
    expect(result.content[0].text).toContain("No data returned");
    // structuredContent should still have chart_type and empty data
    expect(result.structuredContent.chart_type).toBe("bar");
    expect(result.structuredContent.data).toEqual([]);
  });

  it("merges config fields from tool input with title", async () => {
    let capturedPayload: A2UIPayload | null = null;

    const client = createMockClient(async (payload) => {
      capturedPayload = payload;
      return makeA2UIResult({ chart_type: "scatter" });
    });

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractToolHandler(server);
    registerVisualizeTool(server, client);

    await callHandler({
      chart_type: "scatter",
      query: "SELECT x, y FROM points",
      title: "Point Cloud",
      config: { x_field: "x", y_field: "y", color: "#ff0000" },
    });

    // title should be merged into config
    expect(capturedPayload!.config).toEqual({
      title: "Point Cloud",
      x_field: "x",
      y_field: "y",
      color: "#ff0000",
    });
  });

  it("supports all valid chart types", async () => {
    const chartTypes = [
      "bar",
      "line",
      "scatter",
      "area",
      "histogram",
      "pie",
      "icicle",
      "heatmap",
    ] as const;

    for (const chartType of chartTypes) {
      let capturedPayload: A2UIPayload | null = null;

      const client = createMockClient(async (payload) => {
        capturedPayload = payload;
        return makeA2UIResult({ chart_type: chartType });
      });

      const server = new McpServer({ name: "test", version: "0.0.1" });
      const callHandler = extractToolHandler(server);
      registerVisualizeTool(server, client);

      const result = (await callHandler({
        chart_type: chartType,
        query: "SELECT * FROM data",
      })) as { structuredContent: Record<string, unknown> };

      expect(capturedPayload!.chart_type).toBe(chartType);
      expect(result.structuredContent.chart_type).toBe(chartType);
    }
  });
});
