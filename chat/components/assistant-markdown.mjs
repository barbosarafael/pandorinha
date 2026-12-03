import { createElement } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import Prism from "prismjs";
import "prismjs/components/prism-python.js";
import "prismjs/components/prism-bash.js";
import "prismjs/components/prism-json.js";
import "prismjs/components/prism-typescript.js";
import { Copy } from "lucide-react";

function renderTokens(tokens) {
  return tokens.map((token, index) => {
    if (typeof token === "string") return token;
    const content = Array.isArray(token.content) ? renderTokens(token.content) : token.content;
    return createElement("span", { key: index, className: `token ${token.type}` }, content);
  });
}

export function CodeBlock({ code, language }) {
  const name = (language || "").toLowerCase();
  const aliases = { js: "javascript", ts: "typescript", py: "python", sh: "bash", shell: "bash", html: "markup", xml: "markup" };
  const supported = ["javascript", "typescript", "python", "bash", "json", "css", "markup"];
  const grammar = aliases[name] || name;
  let content = code;
  if (supported.includes(grammar) && code.length <= 20000) {
    try { content = renderTokens(Prism.tokenize(code, Prism.languages[grammar])); }
    catch { content = code; }
  }

  return createElement("div", { className: "markdown-code" },
    createElement("div", { className: "markdown-code-header" },
      createElement("span", null, language || "Texto"),
      createElement("button", {
        type: "button",
        "aria-label": "Copiar código",
        title: "Copiar código",
        onClick: async () => {
          try { await navigator.clipboard.writeText(code); }
          catch { globalThis.alert?.("Não foi possível copiar. Selecione o código para copiá-lo manualmente."); }
        },
      }, createElement(Copy, { size: 14, "aria-hidden": true }))),
    createElement("pre", null, createElement("code", language ? { className: `language-${language}` } : null, content)));
}

export function AssistantMarkdown({ text, codeBlockComponent: Block = CodeBlock }) {
  return createElement("div", { className: "assistant-markdown" },
    createElement(Markdown, {
      remarkPlugins: [remarkGfm],
      components: {
        table: ({ node, ...props }) => createElement("div", { className: "markdown-table" }, createElement("table", props)),
        pre: ({ node, children, ...props }) => {
          const codeNode = node?.children?.[0];
          if (codeNode?.tagName !== "code") return createElement("pre", props, children);
          const value = codeNode.children?.map((child) => child.value || "").join("") || "";
          const code = value.endsWith("\n") ? value.slice(0, -1) : value;
          const className = codeNode.properties?.className || [];
          const language = className.find((name) => name.startsWith("language-"))?.slice(9);
          return createElement(Block, { code, language });
        },
      },
    }, text));
}
