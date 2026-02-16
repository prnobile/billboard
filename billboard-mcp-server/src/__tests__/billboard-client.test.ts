/**
 * Tests for BillboardClient — validates correct parsing of actual Flask API responses.
 * All Flask response shapes confirmed from app.py source code.
 */

import { BillboardClient, BillboardClientError } from "../billboard-client.js";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function mockFetch(
  status: number,
  body: unknown,
  ok = status >= 200 && status < 300
): typeof fetch {
  return async () =>
    ({
      ok,
      status,
      json: async () => body,
      text: async () => JSON.stringify(body),
    } as Response);
}

// ---------------------------------------------------------------------------
// health()
// ---------------------------------------------------------------------------

describe("BillboardClient.health()", () => {
  it("normalises database_exists to database_connected on healthy response", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, {
      status: "healthy",
      database: "/home/user/.billboard/data.duckdb",
      database_exists: true,
    });

    const result = await client.health();
    expect(result.status).toBe("healthy");
    expect(result.database_connected).toBe(true);
  });

  it("sets database_connected=false when database_exists is false", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, {
      status: "healthy",
      database_exists: false,
    });

    const result = await client.health();
    expect(result.database_connected).toBe(false);
  });

  it("throws BillboardClientError on 500", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(
      500,
      { status: "unhealthy", error: "DB down" },
      false
    );

    await expect(client.health()).rejects.toThrow(BillboardClientError);
  });

  it("throws BillboardClientError when server unreachable", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = async () => {
      throw new Error("ECONNREFUSED");
    };

    await expect(client.health()).rejects.toThrow(BillboardClientError);
    await expect(client.health()).rejects.toThrow("unreachable");
  });
});

// ---------------------------------------------------------------------------
// listTables()
// ---------------------------------------------------------------------------

describe("BillboardClient.listTables()", () => {
  // Flask returns {tables: [{..., columns: [{name, type}]}]}
  const flaskResponse = {
    tables: [
      {
        table_name: "sales",
        row_count: 100,
        description: "Sales data",
        source_file: "/data/sales.csv",
        created_at: "2026-02-17T12:00:00",
        columns: [
          { name: "region", type: "VARCHAR" },
          { name: "amount", type: "DOUBLE" },
        ],
      },
    ],
  };

  it("normalises columns from [{name,type}] to string[]", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, flaskResponse);

    const result = await client.listTables();
    expect(result).toHaveLength(1);
    expect(result[0].columns).toEqual(["region", "amount"]);
  });

  it("builds column_types Record from column objects", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, flaskResponse);

    const result = await client.listTables();
    expect(result[0].column_types).toEqual({ region: "VARCHAR", amount: "DOUBLE" });
  });

  it("passes through table_name and row_count", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, flaskResponse);

    const result = await client.listTables();
    expect(result[0].table_name).toBe("sales");
    expect(result[0].row_count).toBe(100);
  });
});

// ---------------------------------------------------------------------------
// execute()
// ---------------------------------------------------------------------------

describe("BillboardClient.execute()", () => {
  // Flask /execute returns {success, a2ui: {..., data: [...]}, results, metadata}
  const flaskExecuteResponse = {
    success: true,
    a2ui: {
      version: "1.0",
      query: "SELECT region, SUM(sales) as total FROM data GROUP BY region",
      chart_type: "bar",
      config: { x_field: "region", y_field: "total", title: "Sales by Region" },
      metadata: { title: "Sales by Region" },
      data: [{ region: "East", total: 1200 }, { region: "West", total: 800 }],
    },
    results: [{ region: "East", total: 1200 }, { region: "West", total: 800 }],
    transformed_data: [{ region: "East", total: 1200 }, { region: "West", total: 800 }],
    metadata: { columns: ["region", "total"], column_types: { region: "VARCHAR", total: "DOUBLE" }, row_count: 2 },
  };

  it("extracts a2ui sub-object from Flask response wrapper", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, flaskExecuteResponse);

    const result = await client.execute({
      version: "1.0",
      query: "SELECT region, SUM(sales) as total FROM data GROUP BY region",
      chart_type: "bar",
    });

    expect(result.chart_type).toBe("bar");
    expect(result.data).toHaveLength(2);
    expect(result.data[0].region).toBe("East");
  });

  it("sends POST with correct Content-Type", async () => {
    const client = new BillboardClient("http://localhost:11824");
    let capturedHeaders: Record<string, string> = {};
    (globalThis as Record<string, unknown>).fetch = async (_url: unknown, options: RequestInit) => {
      capturedHeaders = options.headers as Record<string, string>;
      return { ok: true, status: 200, json: async () => flaskExecuteResponse } as Response;
    };

    await client.execute({ version: "1.0", query: "SELECT 1", chart_type: "bar" });
    expect(capturedHeaders["Content-Type"]).toBe("application/json");
  });

  it("throws BillboardClientError when success=false", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(400, {
      success: false,
      error: "A2UI validation failed: missing version",
    }, false);

    await expect(
      client.execute({ version: "1.0", query: "SELECT 1", chart_type: "bar" })
    ).rejects.toThrow(BillboardClientError);
  });
});

// ---------------------------------------------------------------------------
// query()
// ---------------------------------------------------------------------------

describe("BillboardClient.query()", () => {
  it("sends {sql} (not {query}) in request body", async () => {
    const client = new BillboardClient("http://localhost:11824");
    let capturedBody = "";
    (globalThis as Record<string, unknown>).fetch = async (_url: unknown, options: RequestInit) => {
      capturedBody = options.body as string;
      return {
        ok: true,
        status: 200,
        json: async () => ({ success: true, data: [], columns: [], column_types: {}, row_count: 0 }),
      } as Response;
    };

    await client.query("SELECT * FROM sales");
    const parsed = JSON.parse(capturedBody) as Record<string, unknown>;
    expect(parsed["sql"]).toBe("SELECT * FROM sales");
    expect(parsed["query"]).toBeUndefined();
  });

  it("parses Flask response: {success, data, columns, row_count}", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, {
      success: true,
      data: [{ region: "East", sales: 1200 }, { region: "West", sales: 800 }],
      columns: ["region", "sales"],
      column_types: { region: "VARCHAR", sales: "INTEGER" },
      row_count: 2,
    });

    const result = await client.query("SELECT * FROM sales");
    expect(result.columns).toEqual(["region", "sales"]);
    expect(result.row_count).toBe(2);
    expect(result.rows[0]).toEqual(["East", 1200]);
    expect(result.rows[1]).toEqual(["West", 800]);
  });

  it("returns empty result for empty query response", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, {
      success: true,
      data: [],
      columns: [],
      column_types: {},
      row_count: 0,
    });

    const result = await client.query("SELECT * FROM sales WHERE 1=0");
    expect(result.columns).toEqual([]);
    expect(result.row_count).toBe(0);
    expect(result.rows).toHaveLength(0);
  });
});

// ---------------------------------------------------------------------------
// ingest()
// ---------------------------------------------------------------------------

describe("BillboardClient.ingest()", () => {
  it("returns normalised IngestResult from Flask response", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(200, {
      success: true,
      table_name: "my_data",
      row_count: 500,
      columns: ["id", "name", "value"],
      column_types: { id: "INTEGER", name: "VARCHAR", value: "DOUBLE" },
      description: "Test dataset",
    });

    const result = await client.ingest("/data/file.csv", "my_data", "Test dataset");
    expect(result.table_name).toBe("my_data");
    expect(result.row_count).toBe(500);
    expect(result.columns).toContain("id");
    expect(result.column_types["id"]).toBe("INTEGER");
  });

  it("throws BillboardClientError when success=false", async () => {
    const client = new BillboardClient("http://localhost:11824");
    (globalThis as Record<string, unknown>).fetch = mockFetch(400, {
      success: false,
      error: "Unsupported file type: .xyz",
    }, false);

    await expect(
      client.ingest("/data/file.xyz", "bad_table", "Bad data")
    ).rejects.toThrow(BillboardClientError);
  });
});
