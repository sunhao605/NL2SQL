import { apiClient } from "./client";
import type {
  ConversationCreateRequest,
  ConversationDTO,
  ConversationUpdateRequest,
  MessageDTO,
} from "./types";

export const conversationsApi = {
  list: (): Promise<ConversationDTO[]> =>
    apiClient.get<ConversationDTO[]>("/api/conversations"),

  create: (body: ConversationCreateRequest = {}): Promise<ConversationDTO> =>
    apiClient.post<ConversationDTO>("/api/conversations", {
      title: body.title ?? "新对话",
    }),

  update: (id: number, body: ConversationUpdateRequest): Promise<ConversationDTO> =>
    apiClient.patch<ConversationDTO>(`/api/conversations/${id}`, body),

  remove: (id: number): Promise<void> =>
    apiClient.delete(`/api/conversations/${id}`),

  messages: (id: number): Promise<MessageDTO[]> =>
    apiClient.get<MessageDTO[]>(`/api/conversations/${id}/messages`),
};
