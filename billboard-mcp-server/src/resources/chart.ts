/**
 * ui://billboard/chart — chart visualization resource.
 *
 * Serves the self-contained chart HTML bundle built by Vite.
 * Implemented in task billboard-29k.4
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
  // Each UI entry is built into its own subdirectory: dist/ui/{name}/index.html
  const bundlePath = join(__dirname, "../../dist/ui", name, "index.html");
  try {
    return readFileSync(bundlePath, "utf-8");
  } catch {
    // Return a minimal placeholder if the UI hasn't been built yet.
    // Run `npm run build:ui` to build the UI bundles.
    return `<!DOCTYPE html><html><body>
      <p>Billboard UI bundle not built. Run: <code>npm run build:ui</code></p>
    </body></html>`;
  }
}

export function registerChartResource(server: McpServer): void {
  registerAppResource(
    server,
    "billboard-chart",
    "ui://billboard/chart",
    {
      description: "Interactive data visualization powered by Vega-Lite and D3",
    },
    async (_uri: URL) => ({
      contents: [
        {
          uri: "ui://billboard/chart",
          mimeType: RESOURCE_MIME_TYPE,
          text: readUiBundle("chart"),
        },
      ],
    })
  );
}
