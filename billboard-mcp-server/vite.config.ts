import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";
import { resolve } from "path";

// Vite builds each UI resource as a single self-contained HTML file.
// All JS/CSS is inlined — no external resource loading required.
// This is required by the MCP Apps spec (ui:// resources must be self-contained).
//
// Each entry is built into its own subdirectory: dist/ui/{entry}/index.html
// The MCP resource handlers read from dist/ui/{name}/index.html.
//
// Build all entries: vite build && UI_ENTRY=table-browser vite build && UI_ENTRY=data-view vite build

export default defineConfig(() => {
  const entry = process.env.UI_ENTRY ?? "chart";

  return {
    plugins: [viteSingleFile()],
    root: resolve(__dirname, `ui/${entry}`),
    build: {
      outDir: resolve(__dirname, `dist/ui/${entry}`),
      emptyOutDir: true,
    },
  };
});
