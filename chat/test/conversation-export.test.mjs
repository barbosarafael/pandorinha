import { test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ConversationExport, conversationMarkdown } from "../components/conversation-export.mjs";

const Button = ({ children, ...props }) => createElement("button", props, children);

test("isola mensagens originais em ordem, mesmo com cercas e referências incompletas", () => {
  const text = "[ref]: https://example.com\n````\n```js\ntexto\n";
  const long = "a".repeat(300000) + "\n~~~\n```\n[fim]";
  const markdown = conversationMarkdown([
    { role: "user", text }, { role: "agent", text: "privado" },
    { role: "assistant", text: long }, { role: "system", text: "metadados" },
  ]);
  assert.equal(markdown, `## Você\n\n\`\`\`\`\`\n${text}\n\`\`\`\`\`\n\n## Pandorinha\n\n\`\`\`\`\n${long}\n\`\`\`\`\n`);
  assert.doesNotMatch(markdown, /privado|metadados/);
});

test("botão acessível desabilita quando vazio ou ocupado", () => {
  for (const props of [
    { messages: [], busy: false },
    { messages: [{ role: "agent", text: "interno" }, { role: "assistant", text: "" }], busy: false },
    { messages: [{ role: "user", text: "oi" }], busy: true },
  ]) {
    const element = ConversationExport({ ...props, Button });
    assert.equal(element.props.disabled, true);
    assert.match(renderToStaticMarkup(element), /aria-label="Exportar conversa em Markdown"/);
  }
});

test("download local contém apenas as mensagens textuais", async () => {
  const messages = [{ role: "user", text: "oi" }, { role: "agent", text: "interno" }, { role: "assistant", text: "olá" }];
  const element = ConversationExport({ messages, busy: false, Button });
  assert.equal(element.props.disabled, false);
  const originalDocument = globalThis.document;
  const originalCreate = URL.createObjectURL;
  const originalRevoke = URL.revokeObjectURL;
  let blob, clicked = false, revoked;
  const link = { click() { clicked = true; } };
  globalThis.document = { createElement: () => link };
  URL.createObjectURL = (value) => { blob = value; return "blob:local"; };
  URL.revokeObjectURL = (value) => { revoked = value; };
  try {
    element.props.onClick();
    assert.equal(await blob.text(), conversationMarkdown(messages));
    assert.equal(link.download, "conversa-pandorinha.md");
    assert.equal(link.href, "blob:local");
    assert.equal(clicked, true);
    assert.equal(revoked, "blob:local");
  } finally {
    globalThis.document = originalDocument;
    URL.createObjectURL = originalCreate;
    URL.revokeObjectURL = originalRevoke;
  }
});
