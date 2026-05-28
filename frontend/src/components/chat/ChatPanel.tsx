import { Alert, Typography } from "antd";
import { useEffect, useRef } from "react";

import { useChatStore } from "../../stores/chatStore";
import ChatInput from "./ChatInput";
import MessageList from "./MessageList";

export default function ChatPanel() {
  const activeId = useChatStore((s) => s.activeId);
  const processStatus = useChatStore((s) => s.processStatus);
  const streamingMessageId = useChatStore((s) => s.streamingMessageId);
  const getMessages = useChatStore((s) => s.getMessages);
  const sendMessage = useChatStore((s) => s.sendMessage);
  const abortStream = useChatStore((s) => s.abortStream);
  const createConversation = useChatStore((s) => s.createConversation);
  const error = useChatStore((s) => s.error);
  const clearError = useChatStore((s) => s.clearError);

  const listRef = useRef<HTMLDivElement>(null);
  const messages = activeId ? getMessages(activeId) : [];
  const busy = processStatus !== "idle";

  useEffect(() => {
    const el = listRef.current;
    if (!el) return;
    if (typeof el.scrollTo === "function") {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    } else {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages, processStatus]);

  const handleSend = (text: string) => {
    if (!activeId) void createConversation();
    void sendMessage(text);
  };

  if (!activeId) {
    return (
      <div className="chat-panel empty">
        <Typography.Text type="secondary">请选择或新建一个会话</Typography.Text>
      </div>
    );
  }

  return (
    <div className="chat-panel">
      {error && (
        <Alert
          type="error"
          message={error}
          closable
          onClose={clearError}
          style={{ margin: "8px 16px 0" }}
          showIcon
        />
      )}
      <div className="chat-messages" ref={listRef}>
        <MessageList
          messages={messages}
          processStatus={processStatus}
          streaming={Boolean(streamingMessageId)}
        />
      </div>
      <ChatInput disabled={busy} onSend={handleSend} onStop={abortStream} />
    </div>
  );
}
