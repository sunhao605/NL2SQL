/**
 * POST /api/chat/stream — NL2SQL SSE 流式接口
 *
 * 后端返回 text/event-stream，格式：
 *   event: <name>
 *   data: <json>
 *
 * 支持的事件名：status | reasoning | token | sql | done | error
 */

import { streamRequest } from "./client";
import type {
  SseDoneData,
  SseErrorData,
  SseReasoningData,
  SseSqlData,
  SseStatusData,
  SseTokenData,
} from "./types";

export type SseEvent =
  | { type: "status"; data: SseStatusData }
  | { type: "reasoning"; data: SseReasoningData }
  | { type: "token"; data: SseTokenData }
  | { type: "sql"; data: SseSqlData }
  | { type: "done"; data: SseDoneData }
  | { type: "error"; data: SseErrorData };

/**
 * 解析 SSE 文本流，逐事件 yield。
 * 标准 SSE 格式：多行组成一个事件块，以空行分隔。
 */
async function* parseSseStream(
  stream: ReadableStream<Uint8Array>,
): AsyncGenerator<SseEvent> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      // 按空行切分事件块
      const blocks = buffer.split("\n\n");
      // 最后一块可能不完整，保留到下次
      buffer = blocks.pop() ?? "";

      for (const block of blocks) {
        const lines = block.split("\n");
        let eventName = "";
        let dataLine = "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            eventName = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            dataLine = line.slice(6).trim();
          }
        }

        if (!eventName || !dataLine) continue;

        try {
          const parsed: unknown = JSON.parse(dataLine);
          yield { type: eventName, data: parsed } as SseEvent;
        } catch {
          /* ignore malformed JSON */
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * 向 /api/chat/stream 发送问题，返回 SSE 事件异步迭代器。
 * @param conversationId  后端数值型会话 ID
 * @param message         用户输入
 * @param signal          AbortSignal（可选，用于中断）
 */
export async function* streamChat(
  conversationId: number,
  message: string,
  signal?: AbortSignal,
): AsyncGenerator<SseEvent> {
  const res = await streamRequest(
    "/api/chat/stream",
    { conversation_id: conversationId, message },
    signal,
  );

  if (!res.body) {
    throw new Error("SSE 响应没有 body");
  }

  yield* parseSseStream(res.body);
}
