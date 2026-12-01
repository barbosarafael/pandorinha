import { createElement } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function AssistantMarkdown({ text }) {
  return createElement("div", { className: "assistant-markdown" },
    createElement(Markdown, {
      remarkPlugins: [remarkGfm],
      components: {
        table: ({ node, ...props }) => createElement("div", { className: "markdown-table" }, createElement("table", props)),
      },
    }, text));
}
