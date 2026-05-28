/**
 * chatStore — 对接后端真实 API
 *
 * 字段映射（后端 snake_case → 前端 camelCase）：
 *   ConversationDTO.id (number)        → Conversation.id (string)
 *   ConversationDTO.updated_at (ISO)   → Conversation.updatedAt (ms timestamp)
 *   MessageDTO.sql_text                → Message.sqlText
 *   MessageDTO.chart_spec_json (JSON string) → Message.chartSpec (parsed object)
 *   SseDoneData.chart_spec (object)    → Message.chartSpec
 */

import { create } from "zustand";

import { streamChat } from "../api/chat";
import { ApiError } from "../api/client";
import { conversationsApi } from "../api/conversations";
import type { ConversationDTO, MessageDTO } from "../api/types";
import type { ChartSpec, Conversation, Message, ProcessStatus } from "../types/chat";

// ---------------------------------------------------------------------------
// 转换：后端 DTO → 前端 UI 类型
// ---------------------------------------------------------------------------

function dtoToConversation(dto: ConversationDTO): Conversation {
  return {
    id: String(dto.id),
    title: dto.title,
    updatedAt: new Date(dto.updated_at).getTime(),
  };
}

function dtoToMessage(dto: MessageDTO): Message {
  let chartSpec: ChartSpec | undefined;
  if (dto.chart_spec_json) {
    try {
      chartSpec = JSON.parse(dto.chart_spec_json) as ChartSpec;
    } catch {
      /* ignore */
    }
  }
  return {
    id: String(dto.id),
    role: dto.role,
    content: dto.content ?? "",
    sqlText: dto.sql_text ?? undefined,
    chartSpec,
  };
}

// ---------------------------------------------------------------------------
// Store 类型
// ---------------------------------------------------------------------------

interface ChatState {
  conversations: Conversation[];
  activeId: string | null;
  messagesByConv: Record<string, Message[]>;
  processStatus: ProcessStatus;
  streamingMessageId: string | null;
  error: string | null;

  loadConversations: () => Promise<void>;
  loadMessages: (convId: string) => Promise<void>;
  createConversation: () => Promise<string>;
  deleteConversation: (id: string) => Promise<void>;
  renameConversation: (id: string, title: string) => Promise<void>;
  setActive: (id: string) => void;
  getMessages: (id: string) => Message[];
  getActiveChartSpec: () => ChartSpec | undefined;
  sendMessage: (text: string) => Promise<void>;
  abortStream: () => void;
  clearError: () => void;
}

// ---------------------------------------------------------------------------
// 中断控制器（模块级，避免 store 里存 non-serializable 对象）
// ---------------------------------------------------------------------------

let abortController: AbortController | null = null;

// ---------------------------------------------------------------------------
// Store 实现
// ---------------------------------------------------------------------------

export const useChatStore = create<ChatState>()((set, get) => ({
  conversations: [],
  activeId: null,
  messagesByConv: {},
  processStatus: "idle",
  streamingMessageId: null,
  error: null,

  loadConversations: async () => {
    try {
      const dtos = await conversationsApi.list();
      const conversations = dtos.map(dtoToConversation);
      set((s) => ({
        conversations,
        // 若当前 activeId 已不在新列表里，切到第一个
        activeId:
          s.activeId && conversations.some((c) => c.id === s.activeId)
            ? s.activeId
            : (conversations[0]?.id ?? null),
      }));
    } catch (err) {
      set({ error: err instanceof Error ? err.message : String(err) });
    }
  },

  loadMessages: async (convId) => {
    try {
      const dtos = await conversationsApi.messages(parseInt(convId, 10));
      const messages = dtos.map(dtoToMessage);
      set((s) => ({
        messagesByConv: { ...s.messagesByConv, [convId]: messages },
      }));
    } catch (err) {
      set({ error: err instanceof Error ? err.message : String(err) });
    }
  },

  createConversation: async () => {
    const dto = await conversationsApi.create({ title: "新对话" });
    const conv = dtoToConversation(dto);
    set((s) => ({
      conversations: [conv, ...s.conversations],
      activeId: conv.id,
      messagesByConv: { ...s.messagesByConv, [conv.id]: [] },
    }));
    return conv.id;
  },

  deleteConversation: async (id) => {
    await conversationsApi.remove(parseInt(id, 10));
    set((s) => {
      const conversations = s.conversations.filter((c) => c.id !== id);
      const { [id]: _, ...messagesByConv } = s.messagesByConv;
      const activeId =
        s.activeId === id ? (conversations[0]?.id ?? null) : s.activeId;
      return { conversations, messagesByConv, activeId };
    });
  },

  renameConversation: async (id, title) => {
    const trimmed = title.trim() || "新对话";
    const dto = await conversationsApi.update(parseInt(id, 10), {
      title: trimmed,
    });
    set((s) => ({
      conversations: s.conversations.map((c) =>
        c.id === id
          ? { ...c, title: dto.title, updatedAt: new Date(dto.updated_at).getTime() }
          : c,
      ),
    }));
  },

  setActive: (id) => {
    set({ activeId: id, processStatus: "idle" });
    // 若消息尚未加载则立即拉取
    if (!get().messagesByConv[id]) {
      void get().loadMessages(id);
    }
  },

  getMessages: (id) => get().messagesByConv[id] ?? [],

  getActiveChartSpec: () => {
    const { activeId, messagesByConv } = get();
    if (!activeId) return undefined;
    const msgs = messagesByConv[activeId] ?? [];
    for (let i = msgs.length - 1; i >= 0; i--) {
      if (msgs[i].role === "assistant" && msgs[i].chartSpec) {
        return msgs[i].chartSpec;
      }
    }
    return undefined;
  },

  abortStream: () => {
    abortController?.abort();
    abortController = null;
    set({ processStatus: "idle", streamingMessageId: null });
  },

  clearError: () => set({ error: null }),

  sendMessage: async (text) => {
    const trimmed = text.trim();
    if (!trimmed) return;

    let { activeId } = get();
    if (!activeId) {
      activeId = await get().createConversation();
    }

    const convIdNum = parseInt(activeId, 10);

    // 乐观追加用户消息（临时 ID，后端落库后会有真实 ID）
    const tempUserId = `tmp-user-${Date.now()}`;
    const tempAssistantId = `tmp-assist-${Date.now()}`;
    const userMsg: Message = { id: tempUserId, role: "user", content: trimmed };

    set((s) => ({
      messagesByConv: {
        ...s.messagesByConv,
        [activeId!]: [...(s.messagesByConv[activeId!] ?? []), userMsg],
      },
      processStatus: "sql",
      streamingMessageId: tempAssistantId,
      error: null,
    }));

    abortController = new AbortController();

    try {
      let assistantContent = "";
      let sqlText: string | undefined;

      for await (const event of streamChat(convIdNum, trimmed, abortController.signal)) {
        // 检查是否已被 abort
        if (get().streamingMessageId !== tempAssistantId) return;

        switch (event.type) {
          case "status":
            set({ processStatus: event.data.phase });
            break;

          case "token": {
            const fullText = event.data.content;
            assistantContent = fullText;

            // 确保助手消息气泡存在
            const hasBubble = (get().messagesByConv[activeId!] ?? []).some(
              (m) => m.id === tempAssistantId,
            );
            if (!hasBubble) {
              set((s) => ({
                messagesByConv: {
                  ...s.messagesByConv,
                  [activeId!]: [
                    ...(s.messagesByConv[activeId!] ?? []),
                    { id: tempAssistantId, role: "assistant", content: "" },
                  ],
                },
              }));
            }

            // 逐字打字动画（约 8ms/字）
            const CHAR_DELAY = 8;
            for (let i = 1; i <= fullText.length; i++) {
              await new Promise<void>((r) => setTimeout(r, CHAR_DELAY));
              if (get().streamingMessageId !== tempAssistantId) return;
              const partial = fullText.slice(0, i);
              set((s) => ({
                messagesByConv: {
                  ...s.messagesByConv,
                  [activeId!]: (s.messagesByConv[activeId!] ?? []).map((m) =>
                    m.id === tempAssistantId ? { ...m, content: partial } : m,
                  ),
                },
              }));
            }
            break;
          }

          case "sql":
            sqlText = event.data.sql;
            break;

          case "done": {
            const done = event.data;
            const chartSpec = done.chart_spec
              ? (done.chart_spec as ChartSpec)
              : undefined;
            const finalContent = done.content || assistantContent;

            // 用后端真实 message_id 替换临时 ID，补全 sql/chart
            set((s) => {
              const list = s.messagesByConv[activeId!] ?? [];
              const hasAssist = list.some((m) => m.id === tempAssistantId);
              const updatedList = hasAssist
                ? list.map((m) =>
                    m.id === tempAssistantId
                      ? {
                          id: String(done.message_id),
                          role: "assistant" as const,
                          content: finalContent,
                          sqlText: done.sql ?? sqlText,
                          chartSpec,
                        }
                      : m,
                  )
                : [
                    ...list,
                    {
                      id: String(done.message_id),
                      role: "assistant" as const,
                      content: finalContent,
                      sqlText: done.sql ?? sqlText,
                      chartSpec,
                    },
                  ];

              // 更新用户消息 id 为真实值（当前无法从 done 获取，保持 tempId 即可）
              // 更新会话标题（如果后端已改，重新 load 会话列表即可）
              return {
                messagesByConv: { ...s.messagesByConv, [activeId!]: updatedList },
                conversations: s.conversations.map((c) =>
                  c.id === activeId ? { ...c, updatedAt: Date.now() } : c,
                ),
                processStatus: "idle",
                streamingMessageId: null,
              };
            });

            // 刷新会话列表（标题可能被后端更新）
            void get().loadConversations();
            break;
          }

          case "error":
            set({
              error: event.data.message,
              processStatus: "idle",
              streamingMessageId: null,
            });
            return;

          default:
            break;
        }
      }
    } catch (err) {
      if (err instanceof Error && err.name === "AbortError") return;
      set({
        error: err instanceof ApiError ? err.message : String(err),
        processStatus: "idle",
        streamingMessageId: null,
      });
    } finally {
      abortController = null;
    }
  },
}));
