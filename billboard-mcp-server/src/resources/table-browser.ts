/**
 * ui://billboard/table-browser — schema browser resource.
 * Implemented in task billboard-3zi.3
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import {
  registerAppResource,
  RESOURCE_MIME_TYPE,
} from "@modelcontextprotocol/ext-apps/server";
import { readFileSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";

const __dirname = dirname(fileURLToPath(import.meta.url));

function readUiBundle(name: string): string {
  const bundlePath = join(__dirname, "../../dist/ui", name, "index.html");
  try {
    return readFileSync(bundlePath, "utf-8");
  } catch {
    return `<!DOCTYPE html><html><body>
      <p>Billboard UI bundle not built. Run: <code>npm run build:ui</code></p>
    </body></html>`;
  }
}

export function registerTableBrowserResource(server: McpServer): void {
  registerAppResource(
    server,
    "billboard-table-browser",
    "ui://billboard/table-browser",
    {
      description: "Browse DuckDB tables and schemas",
    },
    async (_uri: URL) => ({
      contents: [
        {
          uri: "ui://billboard/table-browser",
          mimeType: RESOURCE_MIME_TYPE,
          text: readUiBundle("table-browser"),
        },
      ],
    })
  );
}
