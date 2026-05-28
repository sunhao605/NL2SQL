import { MOCK_MONTHLY_TREND, MOCK_REGION_SALES } from "./chartData";
import type { ChartSpec } from "../types/chat";

export interface MockReply {
  content: string;
  sqlText: string;
  chartSpec: ChartSpec;
}

export function getMockReply(userText: string): MockReply {
  const lower = userText.toLowerCase();
  if (lower.includes("趋势") || lower.includes("月")) {
    return {
      content:
        "近 6 个月订单金额整体呈上升态势，12 月与 3 月形成两个高点，建议关注季节性促销节奏。",
      sqlText: `SELECT strftime('%Y-%m', order_date) AS month,
       SUM(amount) AS amount
FROM orders
WHERE order_date >= date('now', '-6 months')
GROUP BY month
ORDER BY month;`,
      chartSpec: MOCK_MONTHLY_TREND,
    };
  }

  return {
    content:
      "各区域销售额已统计完成：华东最高，西部相对较低。如需下钻某区域，可继续追问。",
    sqlText: `SELECT region, SUM(amount) AS total_amount
FROM orders
GROUP BY region
ORDER BY total_amount DESC;`,
    chartSpec: MOCK_REGION_SALES,
  };
}
