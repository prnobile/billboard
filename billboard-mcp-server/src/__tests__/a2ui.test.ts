import { buildAsciiTable, A2UIResult } from "../a2ui.js";

describe("buildAsciiTable", () => {
  const baseResult: A2UIResult = {
    version: "1.0",
    query: "SELECT region, sales FROM data",
    chart_type: "bar",
    config: { x_field: "region", y_field: "sales", title: "Sales by Region" },
    metadata: { title: "Sales by Region" },
    data: [
      { region: "East", sales: 1200 },
      { region: "West", sales: 800 },
      { region: "North", sales: 950 },
    ],
  };

  it("includes the chart title", () => {
    const output = buildAsciiTable(baseResult);
    expect(output).toContain("Sales by Region");
  });

  it("includes column headers", () => {
    const output = buildAsciiTable(baseResult);
    expect(output).toContain("region");
    expect(output).toContain("sales");
  });

  it("includes data rows", () => {
    const output = buildAsciiTable(baseResult);
    expect(output).toContain("East");
    expect(output).toContain("1200");
  });

  it("truncates at maxRows", () => {
    const bigResult: A2UIResult = {
      ...baseResult,
      data: Array.from({ length: 15 }, (_, i) => ({ region: `R${i}`, sales: i * 100 })),
    };
    const output = buildAsciiTable(bigResult, 10);
    expect(output).toContain("5 more rows not shown");
  });

  it("handles empty data gracefully", () => {
    const emptyResult: A2UIResult = { ...baseResult, data: [] };
    const output = buildAsciiTable(emptyResult);
    expect(output).toContain("No data returned");
  });

  it("uses chart_type in fallback when no title", () => {
    const noTitle: A2UIResult = {
      ...baseResult,
      config: {},
      metadata: {},
    };
    const output = buildAsciiTable(noTitle);
    expect(output).toContain("bar chart");
  });
});
