/**
 * 后端 API 响应 DTO（与后端 Pydantic schemas 字段一一对应）
 */

// ---------- Auth ----------

export interface LoginRequest {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  username: string;
}

// ---------- Conversations ----------

export interface ConversationDTO {
  id: number;
  title: string;
  created_at: string; // ISO 8601
  updated_at: string; // ISO 8601
}

export interface ConversationCreateRequest {
  title?: string;
}

export interface ConversationUpdateRequest {
  title: string;
}

// ---------- Messages ----------

export interface MessageDTO {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string | null;
  reasoning_content: string | null;
  sql_text: string | null;
  query_result_json: string | null;
  chart_spec_json: string | null;
  created_at: string; // ISO 8601
}

// ---------- Chat Stream ----------

export interface ChatStreamRequest {
  conversation_id: number;
  message: string;
}

/** SSE event: status */
export interface SseStatusData {
  phase: "sql" | "query" | "chart" | "streaming";
}

/** SSE event: reasoning */
export interface SseReasoningData {
  content: string;
}

/** SSE event: token */
export interface SseTokenData {
  content: string;
}

/** SSE event: sql */
export interface SseSqlData {
  sql: string;
}

/** SSE event: done */
export interface SseDoneData {
  content: string;
  reasoning_content: string | null;
  sql: string | null;
  rows: unknown[][] | null;
  chart_spec: ChartSpecDTO | null;
  model: string;
  message_id: number;
}

/** SSE event: error */
export interface SseErrorData {
  message: string;
}

/** chart_spec shape returned by backend (matches frontend ChartSpec exactly) */
export interface ChartSpecDTO {
  chartType: "bar" | "line" | "pie" | "scatter" | "table";
  title: string;
  xField: string;
  yField: string;
  seriesField?: string | null;
  data: Record<string, string | number>[];
}

// ---------- Schema ----------

export interface ColumnInfo {
  name: string;
  type: string;
  not_null: boolean;
  pk: boolean;
}

export interface TableInfo {
  name: string;
  ddl: string | null;
  columns: ColumnInfo[];
  row_count: number;
}

export interface SchemaResponse {
  tables: TableInfo[];
  db_path?: string;
  note?: string;
}
