import { LogoutOutlined } from "@ant-design/icons";
import { Button, Layout, Typography } from "antd";
import { useNavigate } from "react-router-dom";

import ChartPanel from "../charts/ChartPanel";
import ChatPanel from "../chat/ChatPanel";
import SessionSidebar from "../sessions/SessionSidebar";
import { useAuthStore } from "../../stores/authStore";

const { Header, Sider, Content } = Layout;

export default function AppLayout() {
  const logout = useAuthStore((s) => s.logout);
  const username = useAuthStore((s) => s.username);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <Layout className="app-layout">
      <Header className="app-header-bar">
        <Typography.Text className="app-brand">智能问数平台</Typography.Text>
        <Typography.Text className="phase-tag">NL2SQL</Typography.Text>
        <div className="app-header-actions">
          <Typography.Text type="secondary">{username}</Typography.Text>
          <Button type="text" icon={<LogoutOutlined />} onClick={handleLogout}>
            退出
          </Button>
        </div>
      </Header>
      <Layout className="app-body">
        <Sider width={200} className="app-sider" theme="light">
          <SessionSidebar />
        </Sider>
        <Content className="app-chat">
          <ChatPanel />
        </Content>
        <Sider width={380} className="app-chart-sider" theme="light">
          <ChartPanel />
        </Sider>
      </Layout>
    </Layout>
  );
}
