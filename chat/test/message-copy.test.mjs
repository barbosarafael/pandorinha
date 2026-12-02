import { test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MessageCopy } from "../components/message-copy.mjs";

const Button = ({ children, ...props }) => createElement("button", props, children);

test("oferece um botão acessível que copia o conteúdo original da resposta", async () => {
  const text = "# Título\n\n**texto**\n\n```\nlinha\n```";
  const element = MessageCopy({ text, Button });
  const html = renderToStaticMarkup(element);
  assert.match(html, /aria-label="Copiar mensagem"/);
  assert.match(html, /type="button"/);
  let copied;
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { clipboard: { writeText: async (value) => { copied = value; } } } });
  try {
    await element.props.onClick();
    assert.equal(copied, text);
  } finally {
    delete globalThis.navigator;
  }
});

test("informa quando a área de transferência está indisponível ou recusa a cópia", async () => {
  const element = MessageCopy({ text: "resposta", Button });
  const alerts = [];
  const originalAlert = globalThis.alert;
  globalThis.alert = (message) => alerts.push(message);
  try {
    Object.defineProperty(globalThis, "navigator", { configurable: true, value: {} });
    await element.props.onClick();
    Object.defineProperty(globalThis, "navigator", { configurable: true, value: { clipboard: { writeText: async () => { throw new Error("denied"); } } } });
    await element.props.onClick();
    assert.equal(alerts.length, 2);
    assert.match(alerts[0], /Não foi possível copiar/);
  } finally {
    delete globalThis.navigator;
    globalThis.alert = originalAlert;
  }
});
