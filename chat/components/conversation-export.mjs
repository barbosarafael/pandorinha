import { createElement as h } from "react";
import { Download } from "lucide-react";

function exportable(messages) {
  return messages.filter((message) =>
    (message.role === "user" || message.role === "assistant") && typeof message.text === "string" && message.text.length > 0);
}

export function conversationMarkdown(messages) {
  return exportable(messages).map((message) => {
    let length = 3;
    for (const match of message.text.matchAll(/`+/g)) length = Math.max(length, match[0].length + 1);
    const fence = "`".repeat(length);
    return `## ${message.role === "user" ? "Você" : "Pandorinha"}\n\n${fence}\n${message.text}\n${fence}\n`;
  }).join("\n");
}

export function ConversationExport({ messages, busy, Button }) {
  const disabled = busy || exportable(messages).length === 0;
  return h(Button, {
    type: "button",
    "aria-label": "Exportar conversa em Markdown",
    title: "Exportar conversa em Markdown",
    disabled,
    className: "ml-auto rounded bg-transparent p-2 text-zinc-400 hover:bg-white/10 hover:text-zinc-200",
    onClick: () => {
      if (disabled) return;
      const url = URL.createObjectURL(new Blob([conversationMarkdown(messages)], { type: "text/markdown;charset=utf-8" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = "conversa-pandorinha.md";
      link.click();
      URL.revokeObjectURL(url);
    },
  }, h(Download, { size: 18, "aria-hidden": true }));
}
