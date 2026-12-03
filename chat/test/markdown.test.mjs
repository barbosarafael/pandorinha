import { test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { AssistantMarkdown } from "../components/assistant-markdown.mjs";

test("renderiza Markdown GFM sem interpretar HTML bruto nem alterar o texto", () => {
  const text = "# Título\n\n**forte**\n\n- item\n\n| A | B |\n| - | - |\n| 1 | 2 |\n\n```js\nconst x = 1;\n```\n\n<img src=x onerror=alert(1)>";
  const html = renderToStaticMarkup(createElement(AssistantMarkdown, { text }));
  assert.match(html, /<h1>Título<\/h1>/);
  assert.match(html, /<strong>forte<\/strong>/);
  assert.match(html, /<li>item<\/li>/);
  assert.match(html, /<table>/);
  assert.match(html, /<pre><code class="language-js">/);
  assert.match(html, />const<\/span>/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.doesNotMatch(html, /<img/);
  assert.match(text, /^# Título/);
});
