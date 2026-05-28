import type { ChartSpec } from "../types/chat";

export const MOCK_REGION_SALES: ChartSpec = {
  chartType: "bar",
  title: "各区域销售额",
  xField: "region",
  yField: "total_amount",
  seriesField: null,
  data: [
    { region: "华东", total_amount: 128400 },
    { region: "华北", total_amount: 96200 },
    { region: "华南", total_amount: 115600 },
    { region: "西部", total_amount: 48300 },
  ],
};

export const MOCK_MONTHLY_TREND: ChartSpec = {
  chartType: "line",
  title: "近 6 个月订单金额趋势",
  xField: "month",
  yField: "amount",
  seriesField: null,
  data: [
    { month: "2024-10", amount: 82000 },
    { month: "2024-11", amount: 91000 },
    { month: "2024-12", amount: 105000 },
    { month: "2025-01", amount: 88000 },
    { month: "2025-02", amount: 94000 },
    { month: "2025-03", amount: 112000 },
  ],
};
