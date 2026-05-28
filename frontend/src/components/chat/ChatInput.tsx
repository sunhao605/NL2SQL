import { SendOutlined, StopOutlined } from "@ant-design/icons";
import { Button, Input } from "antd";
import { useState } from "react";

interface Props {
  disabled: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
}

export default function ChatInput({ disabled, onSend, onStop }: Props) {
  const [value, setValue] = useState("");

  const submit = () => {
    if (!value.trim() || disabled) return;
    onSend(value);
    setValue("");
  };

  return (
    <div className="chat-input-bar">
      <Input.TextArea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="用自然语言提问，例如：各区域销售额是多少？"
        autoSize={{ minRows: 2, maxRows: 5 }}
        onPressEnter={(e) => {
          if (!e.shiftKey) {
            e.preventDefault();
            submit();
          }
        }}
        disabled={disabled}
      />
      {disabled ? (
        <Button icon={<StopOutlined />} onClick={onStop}>
          停止
        </Button>
      ) : (
        <Button type="primary" icon={<SendOutlined />} onClick={submit}>
          发送
        </Button>
      )}
    </div>
  );
}
