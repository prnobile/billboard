/**
 * Data View UI — implemented in billboard-3zi.4
 */

import { App } from "@modelcontextprotocol/ext-apps";
import type { QueryResult } from "../../src/a2ui.js";

const PAGE_SIZE = 50;

interface State {
  columns: string[];
  rows: unknown[][];
  page: number;
  sortCol: number;
  sortDir: 1 | -1;
}

const state: State = {
  columns: [],
  rows: [],
  page: 0,
  sortCol: -1,
  sortDir: 1,
};

function getSortedRows(): unknown[][] {
  if (state.sortCol < 0) return state.rows;
  return [...state.rows].sort((a, b) => {
    const av = (a as unknown[])[state.sortCol];
    const bv = (b as unknown[])[state.sortCol];
    if (av === bv) return 0;
    return String(av) < String(bv)
      ? -state.sortDir
      : state.sortDir;
  });
}

function renderTable(): void {
  const wrapper = document.getElementById("table-wrapper")!;
  const pagination = document.getElementById("pagination")!;
  const loading = document.getElementById("loading")!;
  const table = document.getElementById("data-table") as HTMLTableElement;
  const rowCount = document.getElementById("row-count")!;
  const pageInfo = document.getElementById("page-info")!;
  const btnPrev = document.getElementById("btn-prev") as HTMLButtonElement;
  const btnNext = document.getElementById("btn-next") as HTMLButtonElement;

  loading.style.display = "none";
  wrapper.style.display = "block";
  pagination.style.display = "flex";

  const sorted = getSortedRows();
  const totalPages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE));
  const pageRows = sorted.slice(state.page * PAGE_SIZE, (state.page + 1) * PAGE_SIZE);

  // Build table
  const thead = document.createElement("thead");
  const headerRow = document.createElement("tr");
  state.columns.forEach((col, i) => {
    const th = document.createElement("th");
    const arrow =
      state.sortCol === i ? (state.sortDir === 1 ? " ↑" : " ↓") : "";
    th.textContent = col + arrow;
    th.addEventListener("click", () => {
      if (state.sortCol === i) {
        state.sortDir = state.sortDir === 1 ? -1 : 1;
      } else {
        state.sortCol = i;
        state.sortDir = 1;
      }
      state.page = 0;
      renderTable();
    });
    headerRow.appendChild(th);
  });
  thead.appendChild(headerRow);

  const tbody = document.createElement("tbody");
  pageRows.forEach((row) => {
    const tr = document.createElement("tr");
    (row as unknown[]).forEach((cell) => {
      const td = document.createElement("td");
      td.textContent = cell == null ? "NULL" : String(cell);
      if (cell == null) td.style.opacity = "0.4";
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });

  table.innerHTML = "";
  table.appendChild(thead);
  table.appendChild(tbody);

  rowCount.textContent = `${state.rows.length.toLocaleString()} rows`;
  pageInfo.textContent = `Page ${state.page + 1} of ${totalPages}`;
  btnPrev.disabled = state.page === 0;
  btnNext.disabled = state.page >= totalPages - 1;
}

function load(result: QueryResult): void {
  state.columns = result.columns;
  state.rows = result.rows;
  state.page = 0;
  state.sortCol = -1;
  state.sortDir = 1;
  renderTable();
}

function exportCsv(): void {
  if (state.columns.length === 0) return;

  const escape = (v: unknown): string => {
    const s = v == null ? "" : String(v);
    return s.includes(",") || s.includes('"') || s.includes("\n")
      ? `"${s.replace(/"/g, '""')}"`
      : s;
  };

  const lines = [
    state.columns.map(escape).join(","),
    ...state.rows.map((row) => (row as unknown[]).map(escape).join(",")),
  ];

  const blob = new Blob([lines.join("\n")], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "billboard-query.csv";
  a.click();
  URL.revokeObjectURL(url);
}

document.getElementById("btn-prev")?.addEventListener("click", () => {
  state.page = Math.max(0, state.page - 1);
  renderTable();
});
document.getElementById("btn-next")?.addEventListener("click", () => {
  const total = Math.ceil(state.rows.length / PAGE_SIZE);
  state.page = Math.min(total - 1, state.page + 1);
  renderTable();
});
document.getElementById("btn-export")?.addEventListener("click", exportCsv);

// MCP App protocol via ext-apps App class
const app = new App(
  { name: "billboard-data-view", version: "0.1.0" },
  {},
  { autoResize: true }
);

app.ontoolresult = (result) => {
  const sc = result.structuredContent as QueryResult | undefined;
  if (sc?.columns && sc?.rows) {
    load(sc);
  }
};

app.connect().catch(console.error);
