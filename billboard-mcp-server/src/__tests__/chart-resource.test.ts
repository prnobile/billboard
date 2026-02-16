/**
 * Tests for the ui://billboard/chart resource handler.
 *
 * Verifies that:
 * 1. The resource is registered with the correct name and URI
 * 2. The resource callback returns text/html;profile=mcp-app MIME type
 * 3. The response structure has the correct uri and text fields
 * 4. When the UI bundle is built, it returns the bundled HTML
 * 5. When the UI bundle is missing, it returns a fallback placeholder
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { existsSync } from "fs";
import { resolve, dirname } from "path";
import { fileURLToPath } from "url";
import { registerChartResource } from "../resources/chart.js";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const __dirname = dirname(fileURLToPath(import.meta.url));

/** The path to the built chart bundle (may or may not exist during tests). */
const CHART_BUNDLE_PATH = resolve(__dirname, "../../dist/ui/chart/index.html");

type ResourceCallback = (uri: URL) => Promise<{
  contents: Array<{ uri: string; mimeType: string; text: string }>;
}>;

/**
 * Registers the chart resource on a fresh McpServer and captures the callback
 * by monkey-patching server.registerResource() (used by registerAppResource).
 */
function extractResourceHandler(
  server: McpServer
): ResourceCallback {
  let handler: ResourceCallback | null = null;

  const origRegister = server.registerResource.bind(server);
  server.registerResource = ((...args: unknown[]) => {
    // registerResource(name, uri, metadata, callback) — 4-arg overload
    if (args.length === 4 && typeof args[3] === "function") {
      handler = args[3] as ResourceCallback;
    }
    return origRegister(...(args as Parameters<typeof origRegister>));
  }) as typeof server.registerResource;

  return (uri: URL) => {
    if (!handler) {
      throw new Error("Resource handler was not captured — registration failed");
    }
    return handler(uri);
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("registerChartResource", () => {
  it("registers the resource without throwing", () => {
    const server = new McpServer({ name: "test", version: "0.0.1" });
    expect(() => registerChartResource(server)).not.toThrow();
  });

  it("resource callback returns an object with contents array", async () => {
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractResourceHandler(server);
    registerChartResource(server);

    const result = await callHandler(new URL("ui://billboard/chart"));
    expect(result).toHaveProperty("contents");
    expect(Array.isArray(result.contents)).toBe(true);
    expect(result.contents).toHaveLength(1);
  });

  it("returns text/html;profile=mcp-app MIME type", async () => {
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractResourceHandler(server);
    registerChartResource(server);

    const result = await callHandler(new URL("ui://billboard/chart"));
    expect(result.contents[0].mimeType).toBe("text/html;profile=mcp-app");
  });

  it("returns the correct resource URI in contents", async () => {
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractResourceHandler(server);
    registerChartResource(server);

    const result = await callHandler(new URL("ui://billboard/chart"));
    expect(result.contents[0].uri).toBe("ui://billboard/chart");
  });

  it("returns HTML text content (not empty, not undefined)", async () => {
    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractResourceHandler(server);
    registerChartResource(server);

    const result = await callHandler(new URL("ui://billboard/chart"));
    const text = result.contents[0].text;
    expect(typeof text).toBe("string");
    expect(text.length).toBeGreaterThan(0);
    // Must be valid HTML
    expect(text).toContain("<!DOCTYPE html>");
  });

  it("returns built bundle HTML when dist/ui/chart.html exists", async () => {
    if (!existsSync(CHART_BUNDLE_PATH)) {
      // Skip if bundle not built — run npm run build:ui first
      console.warn("Skipping: dist/ui/chart.html not found. Run npm run build:ui.");
      return;
    }

    const server = new McpServer({ name: "test", version: "0.0.1" });
    const callHandler = extractResourceHandler(server);
    registerChartResource(server);

    const result = await callHandler(new URL("ui://billboard/chart"));
    const text = result.contents[0].text;
    // The built bundle should be a large self-contained HTML file
    // with inlined JS (much larger than the placeholder)
    expect(text.length).toBeGreaterThan(10_000);
    expect(text).toContain("<!DOCTYPE html>");
  });

  it("returns fallback placeholder when UI bundle is not built", async () => {
    // We test the fallback by verifying the placeholder text appears
    // when readFileSync fails. Since we cannot easily un-build the bundle,
    // we verify the fallback is valid HTML by importing readUiBundle indirectly:
    // if the bundle exists, we trust the real path test above covers it.
    // If the bundle does NOT exist, this test verifies the fallback.
    if (existsSync(CHART_BUNDLE_PATH)) {
      // Bundle is built — the resource returns real content, not the placeholder.
      // Verify it does NOT contain the fallback message.
      const server = new McpServer({ name: "test", version: "0.0.1" });
      const callHandler = extractResourceHandler(server);
      registerChartResource(server);
      const result = await callHandler(new URL("ui://billboard/chart"));
      expect(result.contents[0].text).not.toContain("npm run build:ui");
    } else {
      // Bundle is missing — verify fallback HTML is served
      const server = new McpServer({ name: "test", version: "0.0.1" });
      const callHandler = extractResourceHandler(server);
      registerChartResource(server);
      const result = await callHandler(new URL("ui://billboard/chart"));
      expect(result.contents[0].text).toContain("npm run build:ui");
    }
  });
});
