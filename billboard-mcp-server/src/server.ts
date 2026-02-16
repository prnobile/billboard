#!/usr/bin/env node
/**
 * Billboard MCP Server — stdio and HTTP transport.
 *
 * Exposes Billboard's DuckDB visualizations as MCP tools and ui:// resources,
 * enabling inline chart rendering in Claude Desktop, VS Code, claude.ai web,
 * and other MCP-compatible hosts.
 *
 * Usage:
 *   node dist/server.js            # stdio (Claude Desktop, VS Code)
 *   node dist/server.js --http     # HTTPS/SSE on port 8080 (claude.ai web)
 *   node dist/server.js --http --port 3000
 *
 * Configuration:
 *   BILLBOARD_SERVER_URL  Flask server URL (default: http://localhost:11824)
 */

import { randomUUID } from "node:crypto";
import { createServer as createHttpsServer } from "node:https";
import { readFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { execSync } from "node:child_process";
import { join } from "node:path";

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { createMcpExpressApp } from "@modelcontextprotocol/sdk/server/express.js";

import { BillboardClient } from "./billboard-client.js";

import { registerVisualizeTool } from "./tools/visualize.js";
import { registerIngestTool } from "./tools/ingest.js";
import { registerListTablesTool } from "./tools/tables.js";
import { registerQueryTool } from "./tools/query.js";
import { registerRefreshTool } from "./tools/refresh.js";

import { registerChartResource } from "./resources/chart.js";
import { registerTableBrowserResource } from "./resources/table-browser.js";
import { registerDataViewResource } from "./resources/data-view.js";

function createServer(): { server: McpServer; client: BillboardClient } {
  const server = new McpServer({
    name: "billboard",
    version: "0.1.0",
  });

  const client = new BillboardClient();

  // Register tools
  registerVisualizeTool(server, client);
  registerIngestTool(server, client);
  registerListTablesTool(server, client);
  registerQueryTool(server, client);
  registerRefreshTool(server, client);

  // Register ui:// resources
  registerChartResource(server);
  registerTableBrowserResource(server);
  registerDataViewResource(server);

  return { server, client };
}

async function startStdio(): Promise<void> {
  const { server } = createServer();
  const transport = new StdioServerTransport();
  await server.connect(transport);
  process.stderr.write("Billboard MCP server started (stdio)\n");
}

/**
 * Ensure a self-signed TLS cert exists for local HTTPS.
 * Certs are stored in billboard-mcp-server/.certs/ and gitignored.
 * On first run, generates via openssl. Reuses on subsequent runs.
 */
function ensureCerts(): { key: Buffer; cert: Buffer } {
  const certsDir = join(import.meta.dirname, "..", ".certs");
  const keyPath = join(certsDir, "localhost-key.pem");
  const certPath = join(certsDir, "localhost-cert.pem");

  if (!existsSync(keyPath) || !existsSync(certPath)) {
    mkdirSync(certsDir, { recursive: true });
    process.stderr.write("Generating self-signed TLS certificate...\n");
    execSync(
      `openssl req -x509 -newkey rsa:2048 -keyout "${keyPath}" -out "${certPath}" ` +
        `-days 365 -nodes -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" 2>/dev/null`,
    );
    process.stderr.write(`Certs saved to ${certsDir}/\n`);
  }

  return {
    key: readFileSync(keyPath),
    cert: readFileSync(certPath),
  };
}

async function startHttp(port: number): Promise<void> {
  const app = createMcpExpressApp();

  // Track active sessions: sessionId → { transport, server }
  const sessions = new Map<
    string,
    { transport: StreamableHTTPServerTransport; server: McpServer }
  >();

  // Handle POST /mcp — initialize new sessions or route messages to existing ones
  app.post("/mcp", async (req, res) => {
    const sessionId = req.headers["mcp-session-id"] as string | undefined;

    // Route to existing session
    if (sessionId && sessions.has(sessionId)) {
      const session = sessions.get(sessionId)!;
      await session.transport.handleRequest(req, res, req.body);
      return;
    }

    // New session: create a dedicated server + transport pair
    const { server } = createServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => randomUUID(),
    });

    transport.onclose = () => {
      const sid = transport.sessionId;
      if (sid) {
        sessions.delete(sid);
        process.stderr.write(`Session ${sid} closed\n`);
      }
    };

    await server.connect(transport);

    // Store session after connect (sessionId is set during initialize handshake)
    const sid = transport.sessionId;
    if (sid) {
      sessions.set(sid, { transport, server });
    }

    await transport.handleRequest(req, res, req.body);
  });

  // Handle GET /mcp — SSE stream for server-initiated messages
  app.get("/mcp", async (req, res) => {
    const sessionId = req.headers["mcp-session-id"] as string | undefined;
    if (!sessionId || !sessions.has(sessionId)) {
      res.status(400).json({ error: "Invalid or missing session ID" });
      return;
    }
    const session = sessions.get(sessionId)!;
    await session.transport.handleRequest(req, res);
  });

  // Handle DELETE /mcp — session cleanup
  app.delete("/mcp", async (req, res) => {
    const sessionId = req.headers["mcp-session-id"] as string | undefined;
    if (!sessionId || !sessions.has(sessionId)) {
      res.status(400).json({ error: "Invalid or missing session ID" });
      return;
    }
    const session = sessions.get(sessionId)!;
    await session.transport.handleRequest(req, res);
    sessions.delete(sessionId);
  });

  // Use HTTPS with self-signed cert for claude.ai web compatibility
  const { key, cert } = ensureCerts();
  const httpsServer = createHttpsServer({ key, cert }, app);

  httpsServer.listen(port, "127.0.0.1", () => {
    process.stderr.write(
      `Billboard MCP server started (HTTPS) at https://127.0.0.1:${port}/mcp\n`,
    );
    process.stderr.write(
      `\nFirst time? You'll need to trust the self-signed cert:\n` +
        `  1. Open https://localhost:${port}/mcp in your browser\n` +
        `  2. Accept the security warning / add exception\n` +
        `  3. Then add https://localhost:${port}/mcp in claude.ai Connectors\n\n`,
    );
  });
}

async function main(): Promise<void> {
  const args = process.argv.slice(2);

  if (args.includes("--http")) {
    const portIdx = args.indexOf("--port");
    const port =
      portIdx !== -1 && args[portIdx + 1]
        ? parseInt(args[portIdx + 1], 10)
        : 8080;
    await startHttp(port);
  } else {
    await startStdio();
  }
}

main().catch((err: unknown) => {
  process.stderr.write(`Billboard MCP server error: ${String(err)}\n`);
  process.exit(1);
});
