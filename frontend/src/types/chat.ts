export type ChartType = "bar" | "line" | "pie" | "scatter" | "table";

export interface ChartSpec {
  chartType: ChartType;
  title: string;
  xField: string;
  yField: string;
  seriesField?: string | null;
  data: Record<string, string | number>[];
}

export type ProcessStatus = "idle" | "sql" | "query" | "chart" | "streaming";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sqlText?: string;
  chartSpec?: ChartSpec;
}

export interface Conversation {
  id: string;
  title: string;
  updatedAt: number;
}
