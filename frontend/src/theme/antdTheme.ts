import { theme } from "antd";

/** 科技风深色 Ant Design 主题 */
export const techTheme = {
  algorithm: theme.darkAlgorithm,
  token: {
    colorPrimary: "#00d4ff",
    colorInfo: "#00d4ff",
    colorSuccess: "#10b981",
    colorWarning: "#f59e0b",
    colorError: "#f43f5e",
    colorBgLayout: "#060a12",
    colorBgContainer: "rgba(12, 20, 36, 0.92)",
    colorBgElevated: "rgba(15, 25, 45, 0.95)",
    colorBorder: "rgba(0, 212, 255, 0.18)",
    colorBorderSecondary: "rgba(148, 163, 184, 0.12)",
    colorText: "#e2e8f0",
    colorTextSecondary: "#94a3b8",
    colorTextTertiary: "#64748b",
    borderRadius: 8,
    fontFamily: "'Outfit', 'PingFang SC', 'Microsoft YaHei', sans-serif",
    fontSize: 14,
    controlHeight: 36,
    wireframe: false,
  },
  components: {
    Layout: {
      headerBg: "transparent",
      siderBg: "transparent",
      bodyBg: "transparent",
    },
    Button: {
      primaryShadow: "0 0 20px rgba(0, 212, 255, 0.35)",
    },
    Input: {
      activeBorderColor: "#00d4ff",
      hoverBorderColor: "rgba(0, 212, 255, 0.5)",
    },
    Tabs: {
      inkBarColor: "#00d4ff",
      itemActiveColor: "#00d4ff",
      itemHoverColor: "#67e8f9",
      itemSelectedColor: "#00d4ff",
    },
    Table: {
      headerBg: "rgba(0, 212, 255, 0.08)",
      rowHoverBg: "rgba(0, 212, 255, 0.06)",
    },
  },
};
