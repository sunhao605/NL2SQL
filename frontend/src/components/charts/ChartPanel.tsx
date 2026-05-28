import {
  BarChartOutlined,
  LineChartOutlined,
  PieChartOutlined,
  TableOutlined,
} from "@ant-design/icons";
import { Empty, Table, Tabs, Typography } from "antd";
import ReactECharts from "echarts-for-react";
import { useEffect, useMemo, useState } from "react";

import { useChatStore } from "../../stores/chatStore";
import type { ChartType } from "../../types/chat";
import { buildChartOption } from "../../utils/chartOptions";

type ChartViewTab = "bar" | "pie" | "line" | "table";

function defaultTabFromSpec(chartType: ChartType): ChartViewTab {
  if (chartType === "pie") return "pie";
  if (chartType === "line") return "line";
  if (chartType === "table") return "table";
  return "bar";
}

const CHART_HEIGHT = "calc(100vh - 168px)";

export default function ChartPanel() {
  const chartSpec = useChatStore((s) => s.getActiveChartSpec());
  const [activeTab, setActiveTab] = useState<ChartViewTab>("bar");

  useEffect(() => {
    if (chartSpec) {
      setActiveTab(defaultTabFromSpec(chartSpec.chartType));
    }
  }, [chartSpec]);

  const barOption = useMemo(
    () => (chartSpec ? buildChartOption(chartSpec, "bar") : null),
    [chartSpec],
  );
  const pieOption = useMemo(
    () => (chartSpec ? buildChartOption(chartSpec, "pie") : null),
    [chartSpec],
  );
  const lineOption = useMemo(
    () => (chartSpec ? buildChartOption(chartSpec, "line") : null),
    [chartSpec],
  );

  const tableColumns = useMemo(() => {
    if (!chartSpec?.data.length) return [];
    return Object.keys(chartSpec.data[0]).map((key) => ({
      title: key,
      dataIndex: key,
      key,
      ellipsis: true,
    }));
  }, [chartSpec]);

  if (!chartSpec) {
    return (
      <div className="chart-panel empty">
        <Empty
          image={<BarChartOutlined style={{ fontSize: 48, color: "rgba(0, 212, 255, 0.35)" }} />}
          description="发送问数后，图表将在此展示"
        />
      </div>
    );
  }

  const tabItems = [
    {
      key: "bar",
      label: (
        <span className="chart-tab-label">
          <BarChartOutlined /> 柱状图
        </span>
      ),
      children: (
        <ReactECharts
          option={barOption!}
          style={{ height: CHART_HEIGHT, minHeight: 280 }}
          notMerge
          lazyUpdate
        />
      ),
    },
    {
      key: "pie",
      label: (
        <span className="chart-tab-label">
          <PieChartOutlined /> 饼图
        </span>
      ),
      children: (
        <ReactECharts
          option={pieOption!}
          style={{ height: CHART_HEIGHT, minHeight: 280 }}
          notMerge
          lazyUpdate
        />
      ),
    },
    {
      key: "line",
      label: (
        <span className="chart-tab-label">
          <LineChartOutlined /> 折线图
        </span>
      ),
      children: (
        <ReactECharts
          option={lineOption!}
          style={{ height: CHART_HEIGHT, minHeight: 280 }}
          notMerge
          lazyUpdate
        />
      ),
    },
    {
      key: "table",
      label: (
        <span className="chart-tab-label">
          <TableOutlined /> 表格
        </span>
      ),
      children: (
        <Table
          className="chart-data-table"
          size="small"
          pagination={{ pageSize: 12, size: "small", showSizeChanger: false }}
          scroll={{ y: "calc(100vh - 220px)" }}
          columns={tableColumns}
          dataSource={chartSpec.data.map((row, i) => ({ ...row, key: i }))}
        />
      ),
    },
  ];

  return (
    <div className="chart-panel">
      <Typography.Title level={5} className="chart-panel-title" ellipsis>
        {chartSpec.title}
      </Typography.Title>
      <Tabs
        className="chart-view-tabs"
        activeKey={activeTab}
        onChange={(key) => setActiveTab(key as ChartViewTab)}
        items={tabItems}
        size="small"
        destroyInactiveTabPane={false}
      />
    </div>
  );
}
