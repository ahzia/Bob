"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/Button";
import { inputClassName, Label } from "@/components/ui/Field";

export function ChatInput({
  disabled,
  onSend,
  placeholder,
}: {
  disabled?: boolean;
  onSend: (text: string) => void;
  placeholder?: string;
}) {
  const inputId = useId();
  const [text, setText] = useState("");

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setText("");
  }

  return (
    <form onSubmit={submit} className="flex gap-2 border-t border-border bg-card p-4">
      <div className="min-w-0 flex-1">
        <Label htmlFor={inputId} className="sr-only">
          Message your Agent Pod
        </Label>
        <input
          id={inputId}
          name="message"
          type="text"
          autoComplete="off"
          disabled={disabled}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={placeholder ?? "Message your Agent Pod…"}
          className={inputClassName("mt-0")}
        />
      </div>
      <Button type="submit" disabled={disabled || !text.trim()}>
        {disabled ? "Thinking…" : "Send"}
      </Button>
    </form>
  );
}
