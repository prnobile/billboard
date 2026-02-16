/**
 * BillboardClient — HTTP client for the Billboard Flask server.
 *
 * The Flask server runs on localhost:11824 by default.
 * Override with the BILLBOARD_SERVER_URL environment variable.
 *
 * Actual API shapes confirmed from flask server source (app.py).
 */

import type {
  A2UIPayload,
  A2UIResult,
  HealthResult,
  IngestResult,
  QueryResult,
  TableInfo,
} from "./a2ui.js";

// ---------------------------------------------------------------------------
// Raw response shapes from the Flask server
// ---------------------------------------------------------------------------

interface FlaskTableColumn {
  name: string;
  type: string;
}

interface FlaskTableInfo {
  table_name: string;
  row_count: number;
  description?: string;
  source_file?: string;
  created_at?: string;
  columns: FlaskTableColumn[];
}

interface FlaskTablesResponse {
  tables: FlaskTableInfo[];
}

interface FlaskExecuteResponse {
  success: boolean;
  a2ui: A2UIResult;
  results: Record<string, unknown>[];
  transformed_data: unknown;
  metadata: {
    columns: string[];
    column_types: Record<string, string>;
    row_count: number;
  };
  error?: string;
}

interface FlaskQueryResponse {
  success: boolean;
  data: Record<string, unknown>[];
  columns: string[];
  column_types: Record<string, string>;
  row_count: number;
  error?: string;
}

interface FlaskIngestResponse {
  success: boolean;
  table_name: string;
  row_count: number;
  columns: string[];
  column_types: Record<string, string>;
  description?: string;
  error?: string;
}

interface FlaskHealthResponse {
  status: string;
  database?: string;
  database_exists?: boolean;
  error?: string;
}

// ---------------------------------------------------------------------------
// Error
// ---------------------------------------------------------------------------

export class BillboardClientError extends Error {
  constructor(
    message: string,
    public readonly statusCode?: number
  ) {
    super(message);
    this.name = "BillboardClientError";
  }
}

// ---------------------------------------------------------------------------
// Client
// ---------------------------------------------------------------------------

export class BillboardClient {
  private readonly baseUrl: string;

  constructor(baseUrl?: string) {
    this.baseUrl =
      baseUrl ??
      process.env["BILLBOARD_SERVER_URL"] ??
      "http://localhost:11824";
  }

  private async request<T>(
    path: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${this.baseUrl}${path}`;
    let response: Response;

    try {
      response = await fetch(url, {
        headers: { "Content-Type": "application/json", ...options.headers },
        ...options,
      });
    } catch (err) {
      throw new BillboardClientError(
        `Billboard server unreachable at ${this.baseUrl}. ` +
          `Start it with: billboard server start\n(${String(err)})`
      );
    }

    if (!response.ok) {
      const body = await response.text().catch(() => "");
      throw new BillboardClientError(
        `Billboard server returned ${response.status}: ${body}`,
        response.status
      );
    }

    return response.json() as Promise<T>;
  }

  /**
   * GET /health
   * Actual response: {status, database, database_exists}
   */
  async health(): Promise<HealthResult> {
    const raw = await this.request<FlaskHealthResponse>("/health");
    return {
      status: raw.status,
      database_connected: raw.database_exists ?? raw.status === "healthy",
    };
  }

  /**
   * GET /tables — list all tables with schema metadata.
   * Actual response: {tables: [{table_name, row_count, columns: [{name, type}]}]}
   * Normalised to TableInfo with columns as string[] and column_types as Record.
   */
  async listTables(): Promise<TableInfo[]> {
    const raw = await this.request<FlaskTablesResponse>("/tables");
    return raw.tables.map((t) => ({
      table_name: t.table_name,
      row_count: t.row_count,
      description: t.description,
      columns: t.columns.map((c) => c.name),
      column_types: Object.fromEntries(t.columns.map((c) => [c.name, c.type])),
    }));
  }

  /**
   * POST /execute — run an A2UI payload through DuckDB and transform results.
   * Actual response: {success, a2ui: {version, query, chart_type, config, metadata, data}, results, ...}
   * Returns the a2ui sub-object which contains the transformed data.
   */
  async execute(payload: A2UIPayload): Promise<A2UIResult> {
    const raw = await this.request<FlaskExecuteResponse>("/execute", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    if (!raw.success) {
      throw new BillboardClientError(raw.error ?? "Execute failed");
    }

    // The a2ui field contains the full payload with transformed data embedded.
    // For flat charts: a2ui.data is an array of row objects.
    // For icicle/heatmap: a2ui.data is hierarchical/matrix.
    return raw.a2ui;
  }

  /**
   * POST /query — execute raw SQL and return tabular results.
   * Actual request body: {sql: string}
   * Actual response: {success, data: [...], columns: [...], column_types: {...}, row_count}
   */
  async query(sql: string): Promise<QueryResult> {
    const raw = await this.request<FlaskQueryResponse>("/query", {
      method: "POST",
      body: JSON.stringify({ sql }),
    });

    if (!raw.success) {
      throw new BillboardClientError(raw.error ?? "Query failed");
    }

    const rows = raw.data ?? [];
    const columns = raw.columns ?? (rows.length > 0 ? Object.keys(rows[0]) : []);

    return {
      columns,
      rows: rows.map((row) => columns.map((col) => row[col])),
      row_count: raw.row_count ?? rows.length,
    };
  }

  /**
   * POST /ingest — ingest a CSV, JSON, or Parquet file/URL into DuckDB.
   * Actual response: {success, table_name, row_count, columns, column_types, description}
   */
  async ingest(
    source: string,
    table_name: string,
    description: string
  ): Promise<IngestResult> {
    const raw = await this.request<FlaskIngestResponse>("/ingest", {
      method: "POST",
      body: JSON.stringify({ source, table_name, description }),
    });

    if (!raw.success) {
      throw new BillboardClientError(raw.error ?? "Ingest failed");
    }

    return {
      table_name: raw.table_name,
      row_count: raw.row_count,
      columns: raw.columns,
      column_types: raw.column_types,
    };
  }
}
