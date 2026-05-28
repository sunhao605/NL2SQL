import type { EChartsOption } from "echarts";
import type { ChartSpec, ChartType } from "../types/chat";

const TECH_COLORS = ["#00d4ff", "#22d3ee", "#38bdf8", "#67e8f9", "#5eead4", "#818cf8"];

const axisLineStyle = {
  axisLine: { lineStyle: { color: "rgba(0, 212, 255, 0.25)" } },
  axisLabel: { color: "#94a3b8" },
  splitLine: { lineStyle: { color: "rgba(148, 163, 184, 0.08)" } },
};

/** 根据视图类型生成 ECharts 配置（科技风深色主题） */
export function buildChartOption(
  spec: ChartSpec,
  viewType: Exclude<ChartType, "table" | "scatter"> = "bar",
): EChartsOption {
  const categories = spec.data.map((row) => String(row[spec.xField] ?? ""));
  const values = spec.data.map((row) => Number(row[spec.yField] ?? 0));

  const titleStyle = {
    text: spec.title,
    left: "center" as const,
    textStyle: { fontSize: 14, color: "#e2e8f0", fontWeight: 500 },
  };

  const base = {
    backgroundColor: "transparent",
    color: TECH_COLORS,
    title: titleStyle,
    tooltip: {
      trigger: "axis" as const,
      backgroundColor: "rgba(10, 18, 32, 0.95)",
      borderColor: "rgba(0, 212, 255, 0.3)",
      textStyle: { color: "#e2e8f0" },
    },
    grid: { left: 48, right: 24, top: 48, bottom: 40 },
  };

  if (viewType === "line") {
    return {
      ...base,
      xAxis: { type: "category", data: categories, ...axisLineStyle },
      yAxis: { type: "value", ...axisLineStyle },
      series: [
        {
          type: "line",
          data: values,
          smooth: true,
          lineStyle: { width: 2, color: "#00d4ff" },
          itemStyle: { color: "#00d4ff" },
          areaStyle: {
            color: {
              type: "linear",
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: "rgba(0, 212, 255, 0.35)" },
                { offset: 1, color: "rgba(0, 212, 255, 0.02)" },
              ],
            },
          },
        },
      ],
    };
  }

  if (viewType === "pie") {
    return {
      backgroundColor: "transparent",
      color: TECH_COLORS,
      title: titleStyle,
      tooltip: {
        trigger: "item",
        backgroundColor: "rgba(10, 18, 32, 0.95)",
        borderColor: "rgba(0, 212, 255, 0.3)",
        textStyle: { color: "#e2e8f0" },
      },
      series: [
        {
          type: "pie",
          radius: ["42%", "68%"],
          center: ["50%", "55%"],
          itemStyle: {
            borderRadius: 4,
            borderColor: "#060a12",
            borderWidth: 2,
          },
          label: { color: "#94a3b8" },
          data: spec.data.map((row) => ({
            name: String(row[spec.xField]),
            value: Number(row[spec.yField]),
          })),
        },
      ],
    };
  }

  return {
    ...base,
    xAxis: {
      type: "category",
      data: categories,
      ...axisLineStyle,
      axisLabel: {
        rotate: categories.length > 4 ? 24 : 0,
        color: "#94a3b8",
      },
    },
    yAxis: { type: "value", ...axisLineStyle },
    series: [
      {
        type: "bar",
        data: values,
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "#00d4ff" },
              { offset: 1, color: "rgba(8, 145, 178, 0.6)" },
            ],
          },
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 12,
            shadowColor: "rgba(0, 212, 255, 0.5)",
          },
        },
      },
    ],
  };
}
