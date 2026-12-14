import { render, screen } from "@testing-library/react";
import { createRef, forwardRef } from "react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, expect, test, vi } from "vitest";

import { colors, radius } from "../../tokens/tokens";
import RatingDistributionChart from "./RatingDistributionChart";

const chartStyles = readFileSync(
  resolve("src/components/charts/RatingDistributionChart.css"),
  "utf8",
);

vi.mock("react-chartjs-2", () => ({
  Bar: forwardRef(function Bar({ data, options, ...chartProps }, ref) {
    return (
      <div
        {...chartProps}
        ref={ref}
        role="img"
        data-values={data.datasets[0].data.join(",")}
        data-border-color={data.datasets[0].borderColor}
        data-hover-background={data.datasets[0].hoverBackgroundColor}
        data-border-radius={data.datasets[0].borderRadius}
        data-x-grid={String(options.scales.x.grid.display)}
        data-y-begin-at-zero={String(options.scales.y.beginAtZero)}
        data-tooltip-background={options.plugins.tooltip.backgroundColor}
        data-animation={options.animation === false ? "disabled" : "default"}
      />
    );
  }),
}));

afterEach(() => {
  vi.unstubAllGlobals();
});

test("normalizes the distribution and exposes an accessible summary", () => {
  render(
    <RatingDistributionChart
      distribution={{ again: 2, good: 5 }}
      ariaLabel="Test distribution"
      summaryId="rating-summary-test"
      datasetLabel="Test reviews"
    />,
  );

  const chart = screen.getByRole("img", { name: "Test distribution" });
  expect(chart).toHaveAttribute("data-values", "2,0,5,0");
  expect(chart).toHaveAttribute("aria-describedby", "rating-summary-test");
  expect(chart).toHaveAttribute("data-border-color", colors.textPrimary);
  expect(chart).toHaveAttribute("data-hover-background", colors.bgDark);
  expect(chart).toHaveAttribute("data-border-radius", String(Number.parseFloat(radius.card)));
  expect(chart).toHaveAttribute("data-x-grid", "false");
  expect(chart).toHaveAttribute("data-y-begin-at-zero", "true");
  expect(chart).toHaveAttribute("data-tooltip-background", colors.bgDark);

  const summary = screen.getByRole("list", { name: "Rating summary" });
  expect(summary).toHaveAttribute("id", "rating-summary-test");
  expect(summary).toHaveTextContent("Again2");
  expect(summary).toHaveTextContent("Hard0");
  expect(summary).toHaveTextContent("Good5");
  expect(summary).toHaveTextContent("Easy0");
});

test("disables animation when the user prefers reduced motion", () => {
  vi.stubGlobal("matchMedia", vi.fn().mockReturnValue({ matches: true }));

  render(
    <RatingDistributionChart
      distribution={{}}
      ariaLabel="Reduced distribution"
      summaryId="rating-summary-reduced"
      datasetLabel="Reduced reviews"
    />,
  );

  expect(screen.getByRole("img", { name: "Reduced distribution" })).toHaveAttribute(
    "data-animation",
    "disabled",
  );
});

test("forwards the optional ref to the chart", () => {
  const chartRef = createRef();

  render(
    <RatingDistributionChart
      distribution={{}}
      ariaLabel="Exportable distribution"
      summaryId="rating-summary-export"
      datasetLabel="Exportable reviews"
      chartRef={chartRef}
    />,
  );

  expect(chartRef.current).toBe(screen.getByRole("img", { name: "Exportable distribution" }));
});

test("defines the shared responsive layout", () => {
  expect(chartStyles).toContain(".rating-chart__canvas");
  expect(chartStyles).toContain("min-height: 320px;");
  expect(chartStyles).toContain(".rating-chart__summary");
  expect(chartStyles).toContain("grid-template-columns: repeat(4, minmax(0, 1fr));");
  expect(chartStyles).toContain("@media (max-width: 640px)");
  expect(chartStyles).toContain("grid-template-columns: repeat(2, minmax(0, 1fr));");
});
