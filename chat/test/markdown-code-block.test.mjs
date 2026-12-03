import { test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { unified } from "unified";
import remarkParse from "remark-parse";
import * as markdown from "../components/assistant-markdown.mjs";

const render = (text) => renderToStaticMarkup(createElement(markdown.AssistantMarkdown, { text }));

// Injection lets the integration test inspect the exact value handed to each
// block, without needing a browser or coupling the test to React internals.
function capturedBlocks(text) {
  const blocks = [];
  function Capture(props) {
    blocks.push(props);
    return createElement("pre", null, createElement("code", null, props.code));
  }
  renderToStaticMarkup(createElement(markdown.AssistantMarkdown, { text, codeBlockComponent: Capture }));
  return blocks;
}

test("cada bloco tem linguagem e botão acessível próprios; código inline não tem botão", () => {
  const html = render("`inline`\n\n```js\nconst n = 1;\n```\n\n```\nsem linguagem\n```\n\n```desconhecida\nabc\n```");
  assert.equal((html.match(/<button\b/g) || []).length, 3);
  assert.equal((html.match(/aria-label="Copiar código"/g) || []).length, 3);
  assert.equal((html.match(/type="button"/g) || []).length, 3);
  assert.match(html, /<code>inline<\/code>/);
  assert.match(html, /(?:js|javascript)/i);
  assert.match(html, /(?:texto|plain|sem linguagem)/i);
  assert.match(html, /desconhecida/i);
});

test("entrega a cada bloco o valor mdast exato, sem remover espaços ou quebras reais", () => {
  const source = "```js\r\n  a  \r\n\r\n```\r\n\r\n```\r\n```\r\n\r\n    indentado\r\n    segunda\r\n\r\n```txt\r\n<&\"' 😀\r\n```\r\n\r\n```txt\r\nfim\r\n```\r\n";
  const blocks = capturedBlocks(source);
  assert.deepEqual(blocks.map(({ code }) => code), [
    "  a  \r\n", "", "indentado\r\nsegunda", "<&\"' 😀", "fim",
  ]);
  const mdastValues = unified().use(remarkParse).parse(source).children
    .filter((node) => node.type === "code")
    .map((node) => node.value);
  assert.deepEqual(blocks.map(({ code }) => code), mdastValues);
  assert.equal(blocks[0].language, "js");
  assert.ok(!blocks[1].language);
});

test("realça tokens reais de linguagem conhecida e escapa código e HTML bruto", () => {
  const html = render("```js\nconst x = '<img src=x onerror=alert(1)>';\n```\n\n<img src=x onerror=alert(1)>");
  assert.match(html, /<code\b[^>]*>[\s\S]*<span\b[^>]*>const<\/span>/);
  assert.match(html, /&lt;img/);
  assert.doesNotMatch(html, /<img\b/);
});

test("preserva GFM, código inline e contêiner responsivo para blocos", () => {
  const html = render("| A | B |\n| - | - |\n| 1 | 2 |\n\n~~riscado~~ e `inline`\n\n```\nlonga\n```");
  assert.match(html, /<table>/);
  assert.match(html, /<del>riscado<\/del>/);
  assert.match(html, /<code>inline<\/code>/);
  assert.match(html, /(?:overflow-x-auto|overflow-auto|markdown-code)/);
});

function findButton(element) {
  if (!element || typeof element !== "object") return undefined;
  if (element.type === "button" || element.props?.["aria-label"] === "Copiar código") return element;
  for (const child of [element.props?.children].flat(Infinity)) {
    const result = findButton(child);
    if (result) return result;
  }
}

test("handler copia o valor exato do bloco correspondente", async () => {
  assert.equal(typeof markdown.CodeBlock, "function", "exportar CodeBlock para testar o handler sem DOM");
  const value = "  <x> 😀\n\n";
  const button = findButton(markdown.CodeBlock({ code: value, language: "js" }));
  assert.ok(button?.props.onClick, "botão expõe handler de cópia");
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, "navigator");
  let copied;
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { clipboard: { writeText: async (text) => { copied = text; } } } });
  try {
    await button.props.onClick();
    assert.equal(copied, value);
  } finally {
    if (descriptor) Object.defineProperty(globalThis, "navigator", descriptor);
    else delete globalThis.navigator;
  }
});

test("handler informa falha quando clipboard está indisponível ou rejeita", async () => {
  assert.equal(typeof markdown.CodeBlock, "function", "exportar CodeBlock para testar o handler sem DOM");
  const button = findButton(markdown.CodeBlock({ code: "exemplo", language: "txt" }));
  assert.ok(button?.props.onClick);
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, "navigator");
  const previousAlert = globalThis.alert;
  const alerts = [];
  globalThis.alert = (message) => alerts.push(message);
  try {
    Object.defineProperty(globalThis, "navigator", { configurable: true, value: {} });
    await button.props.onClick();
    Object.defineProperty(globalThis, "navigator", { configurable: true, value: { clipboard: { writeText: async () => { throw new Error("denied"); } } } });
    await button.props.onClick();
    assert.equal(alerts.length, 2);
    assert.match(alerts[0], /não foi possível copiar/i);
    assert.match(alerts[1], /não foi possível copiar/i);
  } finally {
    if (descriptor) Object.defineProperty(globalThis, "navigator", descriptor);
    else delete globalThis.navigator;
    globalThis.alert = previousAlert;
  }
});
