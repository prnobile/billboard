/**
 * Table Browser UI — implemented in billboard-3zi.3
 */

import { App } from "@modelcontextprotocol/ext-apps";
import type { TableInfo } from "../../src/a2ui.js";

interface TablesContent {
  tables: TableInfo[];
}

function render(tables: TableInfo[]): void {
  const loading = document.getElementById("loading")!;
  const container = document.getElementById("tables")!;
  const filterEl = document.getElementById("filter") as HTMLInputElement;

  loading.style.display = "none";

  const draw = (query: string): void => {
    const q = query.toLowerCase();
    const filtered = tables.filter(
      (t) =>
        !q ||
        t.table_name.toLowerCase().includes(q) ||
        t.columns.some((c) => c.toLowerCase().includes(q))
    );

    container.innerHTML = "";
    filtered.forEach((table) => {
      const card = document.createElement("div");
      card.className = "table-card";

      const header = document.createElement("div");
      header.className = "table-header";
      header.innerHTML = `
        <span class="table-name">${table.table_name}</span>
        <span class="table-meta">${table.row_count.toLocaleString()} rows · ${table.columns.length} cols</span>
      `;

      const cols = document.createElement("div");
      cols.className = "table-columns";
      cols.innerHTML = table.columns
        .map(
          (col) =>
            `<div class="col-row">
              <span class="col-name">${col}</span>
              <span class="col-type">${table.column_types?.[col] ?? ""}</span>
            </div>`
        )
        .join("");

      header.addEventListener("click", () => cols.classList.toggle("open"));
      card.appendChild(header);
      card.appendChild(cols);
      container.appendChild(card);
    });
  };

  filterEl.addEventListener("input", () => draw(filterEl.value));
  draw("");
}

// MCP App protocol via ext-apps App class
const app = new App(
  { name: "billboard-table-browser", version: "0.1.0" },
  {},
  { autoResize: true }
);

app.ontoolresult = (result) => {
  const content = result.structuredContent as TablesContent | undefined;
  render(content?.tables ?? []);
};

app.connect().catch(console.error);
