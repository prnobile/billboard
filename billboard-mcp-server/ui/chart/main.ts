/**
 * Billboard Chart UI — MCP App entry point.
 *
 * Receives tool results via the MCP App protocol (ext-apps App class) and
 * renders visualizations using Vega-Lite (standard charts) or D3.js (icicle, heatmap).
 */

import embed, { VisualizationSpec } from "vega-embed";
import * as d3 from "d3";
import { App } from "@modelcontextprotocol/ext-apps";
import { getTheme, buildVegaTheme, ThemeConfig } from "./theme.js";
import type { ChartStructuredContent } from "../../src/a2ui.js";

// ---------------------------------------------------------------------------
// Vega-Lite chart rendering
// ---------------------------------------------------------------------------

function buildVegaSpec(
  content: ChartStructuredContent,
  theme: ThemeConfig,
  chartHeight: number
): VisualizationSpec {
  const { chart_type, data, config } = content;
  const title = config?.title ?? content.metadata?.title;
  const baseConfig = buildVegaTheme(theme);

  const base = {
    $schema: "https://vega.github.io/schema/vega-lite/v5.json",
    data: { values: data },
    config: baseConfig,
    width: "container",
    height: chartHeight,
    ...(title ? { title: { text: title, color: theme.textColor } } : {}),
  };

  switch (chart_type) {
    case "bar":
      return {
        ...base,
        mark: { type: "bar", color: theme.accentColor },
        encoding: {
          x: { field: config?.x_field ?? "x", type: "nominal", axis: { labelAngle: -30 } },
          y: { field: config?.y_field ?? "y", type: "quantitative" },
          ...(config?.color_field
            ? { color: { field: config.color_field, type: "nominal" } }
            : {}),
          tooltip: [
            { field: config?.x_field ?? "x" },
            { field: config?.y_field ?? "y", format: "," },
          ],
        },
      };

    case "line":
      return {
        ...base,
        mark: { type: "line", color: theme.accentColor, point: true },
        encoding: {
          x: { field: config?.x_field ?? "x", type: "ordinal" },
          y: { field: config?.y_field ?? "y", type: "quantitative" },
          ...(config?.color_field
            ? { color: { field: config.color_field, type: "nominal" } }
            : {}),
          tooltip: [
            { field: config?.x_field ?? "x" },
            { field: config?.y_field ?? "y", format: "," },
          ],
        },
      };

    case "scatter":
      return {
        ...base,
        mark: { type: "point", color: theme.accentColor },
        encoding: {
          x: { field: config?.x_field ?? "x", type: "quantitative", scale: { zero: false } },
          y: { field: config?.y_field ?? "y", type: "quantitative", scale: { zero: false } },
          ...(config?.color_field
            ? { color: { field: config.color_field, type: "nominal" } }
            : {}),
          ...(config?.size_field
            ? { size: { field: config.size_field, type: "quantitative" } }
            : {}),
          tooltip: Object.keys(data[0] ?? {}).map((f) => ({ field: f })),
        },
      };

    case "area":
      return {
        ...base,
        mark: { type: "area", color: theme.accentColor, opacity: 0.7 },
        encoding: {
          x: { field: config?.x_field ?? "x", type: "ordinal" },
          y: { field: config?.y_field ?? "y", type: "quantitative" },
          tooltip: [
            { field: config?.x_field ?? "x" },
            { field: config?.y_field ?? "y", format: "," },
          ],
        },
      };

    case "histogram":
      return {
        ...base,
        mark: { type: "bar", color: theme.accentColor },
        encoding: {
          x: {
            field: config?.x_field ?? "x",
            type: "quantitative",
            bin: true,
          },
          y: { aggregate: "count", type: "quantitative" },
        },
      };

    case "pie": {
      // Auto-detect fields from data when config doesn't specify them
      const firstRow = data[0] ?? {};
      const fields = Object.keys(firstRow);
      const stringFields = fields.filter((f) => typeof firstRow[f] === "string");
      const numFields = fields.filter((f) => typeof firstRow[f] === "number");
      const labelField =
        config?.label_field ?? config?.x_field ?? stringFields[0] ?? fields[0] ?? "label";
      const valueField =
        config?.value_field ?? config?.y_field ?? numFields[0] ?? fields[1] ?? "value";
      return {
        ...base,
        mark: { type: "arc" },
        encoding: {
          theta: { field: valueField, type: "quantitative" },
          color: { field: labelField, type: "nominal" },
          tooltip: [
            { field: labelField },
            { field: valueField, format: "," },
          ],
        },
      };
    }

    default:
      return {
        ...base,
        mark: { type: "bar", color: theme.accentColor },
        encoding: {
          x: { field: Object.keys(data[0] ?? { x: 0 })[0], type: "nominal" },
          y: { field: Object.keys(data[0] ?? { x: 0, y: 0 })[1], type: "quantitative" },
        },
      };
  }
}

// ---------------------------------------------------------------------------
// D3 icicle chart rendering
// ---------------------------------------------------------------------------

interface HierarchyNode {
  name: string;
  value?: number;
  children?: HierarchyNode[];
}

function renderIcicle(
  el: HTMLElement,
  data: HierarchyNode,
  width: number,
  height: number,
  theme: ThemeConfig
): void {
  const root = d3
    .hierarchy(data)
    .sum((d) => d.value ?? 0)
    .sort((a, b) => (b.value ?? 0) - (a.value ?? 0));

  const fullHeight = height;
  const partition = d3.partition<HierarchyNode>().size([width, fullHeight]).padding(1);
  partition(root);

  // Root height offset — hide the root row
  const rootHeight = (root as any).y1 - (root as any).y0;
  const visibleHeight = fullHeight - rootHeight + 30;

  // Color by depth (matches browser version)
  const color = d3.scaleOrdinal<number, string>().domain(d3.range(10)).range(d3.schemeTableau10);

  // Tooltip div (matches browser D3Utils.createTooltip style)
  const tooltip = d3
    .select(el)
    .append("div")
    .style("position", "absolute")
    .style("pointer-events", "none")
    .style("background", "rgba(0, 0, 0, 0.85)")
    .style("color", "#fff")
    .style("padding", "8px 12px")
    .style("border-radius", "6px")
    .style("font-size", "12px")
    .style("font-family", "system-ui, sans-serif")
    .style("line-height", "1.5")
    .style("box-shadow", "0 2px 8px rgba(0,0,0,0.3)")
    .style("opacity", "0")
    .style("z-index", "100")
    .style("max-width", "280px");

  // Make container position:relative for tooltip positioning
  el.style.position = "relative";
  el.style.overflow = "hidden";

  const svg = d3
    .select(el)
    .append("svg")
    .attr("width", width)
    .attr("height", visibleHeight)
    .attr("viewBox", `0 0 ${width} ${visibleHeight}`)
    .style("font-family", "system-ui, sans-serif")
    .style("font-size", "11px")
    .style("cursor", "pointer");

  let focus: d3.HierarchyRectangularNode<HierarchyNode> = root as any;

  const visibleNodes = root.descendants().filter((d) => d.depth > 0);

  const cell = svg
    .selectAll("g.cell")
    .data(visibleNodes)
    .join("g")
    .attr("class", "cell");

  // Rectangles
  const rects = cell
    .append("rect")
    .attr("x", (d: any) => d.x0)
    .attr("y", (d: any) => d.y0 - rootHeight)
    .attr("width", (d: any) => d.x1 - d.x0)
    .attr("height", (d: any) => d.y1 - d.y0)
    .attr("fill", (d) => color(d.depth))
    .attr("fill-opacity", 0.6)
    .attr("stroke", theme.background)
    .attr("stroke-width", 0.5)
    .attr("cursor", "pointer");

  // Hover: opacity change (matches browser D3Utils.applyHover)
  rects
    .on("mouseenter", function () {
      d3.select(this).attr("fill-opacity", 0.9);
    })
    .on("mouseleave", function () {
      d3.select(this).attr("fill-opacity", 0.6);
    });

  // Tooltip (matches browser D3Utils.applyTooltip + buildTooltipHTML)
  rects
    .on("mouseover", (_event, d) => {
      const path: string[] = [];
      let node: d3.HierarchyNode<HierarchyNode> | null = d;
      while (node && node.parent) {
        path.unshift(node.data.name);
        node = node.parent;
      }

      let html = `<div style="font-weight:600;margin-bottom:4px;font-size:13px">${d.data.name}</div>`;
      html += `<div><span style="opacity:0.7">Value:</span> ${d3.format(",")(d.value ?? 0)}</div>`;
      html += `<div><span style="opacity:0.7">Depth:</span> Level ${d.depth}</div>`;
      if (path.length > 1) {
        html += `<div style="margin-top:4px;padding-top:4px;border-top:1px solid rgba(255,255,255,0.2)">`;
        html += `<span style="opacity:0.7">Path:</span><br/>${path.join(" → ")}`;
        html += `</div>`;
      }
      if (d.children) {
        html += `<div style="opacity:0.7;margin-top:2px">${d.children.length} subcategories</div>`;
      }

      tooltip.html(html).style("opacity", "1");
    })
    .on("mousemove", (event) => {
      const containerRect = el.getBoundingClientRect();
      const x = event.clientX - containerRect.left;
      const y = event.clientY - containerRect.top;
      const tipNode = tooltip.node() as HTMLElement;
      const tipW = tipNode.offsetWidth || 200;
      const tipH = tipNode.offsetHeight || 60;

      // Flip left if tooltip would overflow right edge
      const left = x + 15 + tipW > containerRect.width ? x - tipW - 10 : x + 15;
      // Flip down if tooltip would overflow top
      const top = y - 10 < 0 ? y + 15 : y - tipH > 0 ? y - tipH : y - 10;

      tooltip
        .style("left", `${Math.max(0, left)}px`)
        .style("top", `${Math.max(0, top)}px`);
    })
    .on("mouseout", () => {
      tooltip.style("opacity", "0");
    });

  // Labels — two-line tspans (name + value)
  const labels = cell
    .append("text")
    .attr("x", (d: any) => d.x0 + 4)
    .attr("y", (d: any) => d.y0 - rootHeight + 13)
    .attr("fill", theme.textColor)
    .attr("font-size", "11px")
    .attr("font-weight", "bold")
    .attr("pointer-events", "none")
    .style("user-select", "none");

  labels
    .append("tspan")
    .attr("x", (d: any) => d.x0 + 4)
    .text((d: any) => (d.x1 - d.x0 > 50 ? d.data.name : ""));

  labels
    .append("tspan")
    .attr("x", (d: any) => d.x0 + 4)
    .attr("dy", "1.2em")
    .attr("font-size", "10px")
    .attr("font-weight", "normal")
    .text((d: any) =>
      d.x1 - d.x0 > 60 && d.y1 - d.y0 > 25
        ? (d.value ?? 0).toLocaleString()
        : ""
    );

  // Click to zoom (matches browser clicked function)
  function clicked(_event: any, p: d3.HierarchyRectangularNode<HierarchyNode>): void {
    const newFocus = focus === p ? (p.parent ?? root) : p;
    focus = newFocus as any;

    const yOffset = focus === root ? rootHeight : (focus as any).y0;

    visibleNodes.forEach((d: any) => {
      const f = focus as any;
      d.target = {
        x0: ((d.x0 - f.x0) / (f.x1 - f.x0)) * width,
        x1: ((d.x1 - f.x0) / (f.x1 - f.x0)) * width,
        y0: d.y0 - yOffset,
        y1: d.y1 - yOffset,
      };
    });

    const t = cell.transition().duration(750);

    t.select("rect")
      .attr("x", (d: any) => d.target.x0)
      .attr("y", (d: any) => d.target.y0)
      .attr("width", (d: any) => d.target.x1 - d.target.x0)
      .attr("height", (d: any) => d.target.y1 - d.target.y0);

    t.selectAll("text")
      .attr("x", (d: any) => d.target.x0 + 4)
      .attr("y", (d: any) => d.target.y0 + 13);

    t.selectAll("text tspan:first-child")
      .attr("x", (d: any) => d.target.x0 + 4)
      .tween("text", function (this: SVGTSpanElement, d: any) {
        return () => {
          this.textContent = d.target.x1 - d.target.x0 > 50 ? d.data.name : "";
        };
      });

    t.selectAll("text tspan:last-child")
      .attr("x", (d: any) => d.target.x0 + 4)
      .tween("text", function (this: SVGTSpanElement, d: any) {
        return () => {
          this.textContent =
            d.target.x1 - d.target.x0 > 60 && d.target.y1 - d.target.y0 > 25
              ? (d.value ?? 0).toLocaleString()
              : "";
        };
      });
  }

  rects.on("click", clicked);

  // Footer hint
  svg
    .append("text")
    .attr("x", width / 2)
    .attr("y", visibleHeight - 8)
    .attr("text-anchor", "middle")
    .attr("font-size", "12px")
    .attr("fill", theme.textColor)
    .attr("fill-opacity", 0.4)
    .text("Click any segment to zoom in/out");
}

// ---------------------------------------------------------------------------
// State for refresh
// ---------------------------------------------------------------------------

let lastContent: ChartStructuredContent | null = null;

async function renderChart(content: ChartStructuredContent): Promise<void> {
  lastContent = content;

  const container = document.getElementById("chart-container")!;
  const loading = document.getElementById("loading")!;
  const toolbar = document.getElementById("toolbar")!;
  const titleEl = document.getElementById("chart-title")!;

  loading.style.display = "none";
  toolbar.style.display = "flex";
  container.style.display = "block";

  const title = content.config?.title ?? content.metadata?.title ?? "";
  titleEl.textContent = String(title);

  // Fixed pixel height — autoResize tells the host how tall we are
  const chartH = 450;

  container.innerHTML = "";
  const el = document.createElement("div");
  el.style.width = "100%";
  el.style.height = `${chartH}px`;
  container.appendChild(el);

  const theme = getTheme();

  if (content.chart_type === "icicle") {
    const hierData = content.data as unknown as HierarchyNode;
    const width = el.clientWidth || 700;
    el.style.height = "auto"; // let the renderer control height
    renderIcicle(el, hierData, width, chartH, theme);
    return;
  }

  if (content.chart_type === "heatmap") {
    el.textContent = "heatmap chart renderer coming in Phase 2";
    return;
  }

  const spec = buildVegaSpec(content, theme, chartH);
  await embed(el, spec, { actions: false, renderer: "svg", theme: "dark" });
}

// ---------------------------------------------------------------------------
// Boot — MCP App protocol via ext-apps App class
// ---------------------------------------------------------------------------

const app = new App(
  { name: "billboard-chart", version: "0.1.0" },
  {},
  { autoResize: true }
);

app.ontoolresult = (result) => {
  const sc = result.structuredContent as ChartStructuredContent | undefined;
  if (sc) {
    renderChart(sc).catch(console.error);
  }
};

app.ontoolinput = (input) => {
  const args = input.arguments as ChartStructuredContent | undefined;
  if (args?.data && args?.chart_type) {
    renderChart(args).catch(console.error);
  }
};

app.connect().catch(console.error);

// Refresh button — call server tool via the App protocol
document.getElementById("btn-refresh")?.addEventListener("click", async () => {
  if (lastContent) {
    try {
      const result = await app.callServerTool({
        name: "billboard_refresh_chart",
        arguments: {
          query: lastContent.config?.["query"] ?? "",
          chart_type: lastContent.chart_type,
          config: lastContent.config,
        },
      });
      const sc = result.structuredContent as ChartStructuredContent | undefined;
      if (sc) {
        renderChart(sc).catch(console.error);
      }
    } catch (err) {
      console.error("Refresh failed:", err);
    }
  }
});
