import { createElement as h } from "react";
import { Copy } from "lucide-react";

export function MessageCopy({ text, Button }) {
  return h(Button, {
    type: "button",
    "aria-label": "Copiar mensagem",
    title: "Copiar mensagem",
    className: "ml-2 rounded bg-transparent p-1 text-zinc-400 hover:bg-white/10 hover:text-zinc-200",
    onClick: async () => {
      try { await navigator.clipboard.writeText(text); }
      catch { globalThis.alert?.("Não foi possível copiar. Selecione a mensagem para copiá-la manualmente."); }
    },
  }, h(Copy, { size: 14, "aria-hidden": true }));
}
