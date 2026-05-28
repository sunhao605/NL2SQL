import { CodeOutlined, RobotOutlined, UserOutlined } from "@ant-design/icons";
import { Collapse, Spin, Typography } from "antd";

import type { Message, ProcessStatus } from "../../types/chat";

interface Props {
  messages: Message[];
  processStatus: ProcessStatus;
  streaming: boolean;
}

const STATUS_LABEL: Record<ProcessStatus, string | null> = {
  idle: null,
  sql: "正在生成 SQL…",
  query: "正在查询数据库…",
  chart: "正在生成图表…",
  streaming: "正在生成回答…",
};

export default function MessageList({ messages, processStatus, streaming }: Props) {
  const statusLabel = STATUS_LABEL[processStatus];

  return (
    <div className="message-list">
      {messages.map((msg) => (
        <div
          key={msg.id}
          className={msg.role === "user" ? "message-row user" : "message-row assistant"}
        >
          <div className="message-avatar">
            {msg.role === "user" ? <UserOutlined /> : <RobotOutlined />}
          </div>
          <div className="message-bubble">
            <Typography.Paragraph style={{ marginBottom: 0, whiteSpace: "pre-wrap" }}>
              {msg.content}
              {streaming && msg.role === "assistant" && !msg.sqlText && (
                <span className="cursor-blink">▍</span>
              )}
            </Typography.Paragraph>
            {msg.sqlText && (
              <Collapse
                size="small"
                className="sql-collapse"
                items={[
                  {
                    key: "sql",
                    label: (
                      <span>
                        <CodeOutlined /> 查看 SQL
                      </span>
                    ),
                    children: (
                      <pre className="sql-block">
                        <code>{msg.sqlText}</code>
                      </pre>
                    ),
                  },
                ]}
              />
            )}
          </div>
        </div>
      ))}
      {statusLabel && (
        <div className="process-status">
          <Spin size="small" />
          <Typography.Text type="secondary">{statusLabel}</Typography.Text>
        </div>
      )}
    </div>
  );
}
