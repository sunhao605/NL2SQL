import { DeleteOutlined, EditOutlined, PlusOutlined } from "@ant-design/icons";
import { Button, Input, List, Popconfirm, Spin, Typography } from "antd";
import { useEffect, useState } from "react";

import { useChatStore } from "../../stores/chatStore";

export default function SessionSidebar() {
  const conversations = useChatStore((s) => s.conversations);
  const activeId = useChatStore((s) => s.activeId);
  const createConversation = useChatStore((s) => s.createConversation);
  const deleteConversation = useChatStore((s) => s.deleteConversation);
  const renameConversation = useChatStore((s) => s.renameConversation);
  const setActive = useChatStore((s) => s.setActive);
  const loadConversations = useChatStore((s) => s.loadConversations);
  const loadMessages = useChatStore((s) => s.loadMessages);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [loading, setLoading] = useState(false);

  // 挂载时从后端加载会话列表
  useEffect(() => {
    setLoading(true);
    void loadConversations().finally(() => setLoading(false));
  }, [loadConversations]);

  // activeId 变化时确保消息已加载
  useEffect(() => {
    if (activeId) {
      void loadMessages(activeId);
    }
  }, [activeId, loadMessages]);

  const sorted = [...conversations].sort((a, b) => b.updatedAt - a.updatedAt);

  const startRename = (id: string, title: string) => {
    setEditingId(id);
    setEditTitle(title);
  };

  const commitRename = () => {
    if (editingId) {
      void renameConversation(editingId, editTitle);
      setEditingId(null);
    }
  };

  const handleCreate = () => {
    void createConversation();
  };

  const handleDelete = (id: string) => {
    void deleteConversation(id);
  };

  return (
    <div className="session-sidebar">
      <Button
        type="primary"
        icon={<PlusOutlined />}
        size="small"
        block
        className="new-session-btn"
        onClick={handleCreate}
      >
        新建
      </Button>
      <Typography.Text type="secondary" className="session-hint">
        {loading ? <Spin size="small" /> : "历史"}
      </Typography.Text>
      <List
        className="session-list"
        dataSource={sorted}
        locale={{ emptyText: "暂无会话，点击上方新建" }}
        renderItem={(item) => (
          <List.Item
            className={item.id === activeId ? "session-item active" : "session-item"}
            onClick={() => setActive(item.id)}
          >
            {editingId === item.id ? (
              <Input
                size="small"
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
                onPressEnter={commitRename}
                onBlur={commitRename}
                autoFocus
                onClick={(e) => e.stopPropagation()}
              />
            ) : (
              <div className="session-item-main">
                <Typography.Text ellipsis>{item.title}</Typography.Text>
                <div className="session-item-actions" onClick={(e) => e.stopPropagation()}>
                  <Button
                    type="text"
                    size="small"
                    icon={<EditOutlined />}
                    onClick={() => startRename(item.id, item.title)}
                  />
                  <Popconfirm
                    title="删除此会话？"
                    onConfirm={() => handleDelete(item.id)}
                  >
                    <Button type="text" size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </div>
              </div>
            )}
          </List.Item>
        )}
      />
    </div>
  );
}
