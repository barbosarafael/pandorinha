"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowUp, Sparkles } from "lucide-react";
import { Button } from "../components/ui/button";

type Message = { role: "user" | "assistant" | "agent"; text: string };
export default function Chat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    fetch("/api/chat").then(async (r) => {
      if (!r.ok) throw new Error(await r.text());
      setMessages(await r.json()); setReady(true);
    }).catch((e) => setError(e.message));
  }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);

  async function send(e: FormEvent) {
    e.preventDefault();
    const value = text.trim();
    if (!value || busy || !ready) return;
    setText(""); setError(""); setBusy(true);
    setMessages((m) => [...m, { role: "user", text: value }, { role: "assistant", text: "" }]);
    try {
      const response = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: value }) });
      if (!response.ok || !response.body) throw new Error(await response.text());
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      while (true) {
        const part = await reader.read();
        if (part.done) break;
        buffer += part.value;
        const lines = buffer.split("\n"); buffer = lines.pop() || "";
        for (const line of lines) {
          const event = JSON.parse(line);
          if (event.error) throw new Error(event.error);
          if (event.agent) setMessages((m) => [...m, { role: "agent", text: event.agent }, { role: "assistant", text: "" }]);
          if (event.delta) setMessages((m) => m.map((item, i) => i === m.length - 1 ? { ...item, text: item.text + event.delta } : item));
        }
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Erro ao enviar mensagem."); }
    finally { setBusy(false); }
  }
  return <main className="flex h-dvh flex-col">
    <header className="flex h-16 shrink-0 items-center gap-3 border-b border-white/10 px-5 sm:px-8">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-indigo-500/20 text-indigo-300"><Sparkles size={19}/></span>
      <div><h1 className="text-sm font-semibold">Pandorinha</h1><p className="text-xs text-zinc-500">Seu espaço de conversa</p></div>
    </header>
    <section aria-label="Conversa" className="flex-1 overflow-y-auto px-4 py-8">
      <div className="mx-auto flex max-w-3xl flex-col gap-6">
        {messages.length === 0 && <div className="mt-24 text-center"><Sparkles className="mx-auto mb-5 text-indigo-400" size={32}/><h2 className="text-2xl font-semibold">Olá, como posso ajudar?</h2><p className="mt-2 text-sm text-zinc-500">Comece uma conversa com o OpenCode.</p></div>}
        {messages.map((message, i) => message.text && (message.role === "agent" ? <p key={i} className="text-xs text-indigo-300">Agente acionado: {message.text}</p> : <div key={i} className={message.role === "user" ? "ml-auto max-w-[85%] rounded-2xl bg-indigo-500/20 px-4 py-3" : "max-w-[95%] px-1 py-2"}><p className="mb-2 text-xs font-semibold text-zinc-400">{message.role === "user" ? "Você" : "Pandorinha"}</p><p className="whitespace-pre-wrap break-words text-sm leading-7">{message.text}</p></div>))}
        {busy && <p role="status" className="animate-pulse text-sm text-zinc-400">Processando...</p>}
        {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
        <div ref={end}/>
      </div>
    </section>
    <div className="px-4 pb-5"><form onSubmit={send} className="mx-auto flex max-w-3xl items-end gap-3 rounded-2xl border border-white/10 bg-[#191c22] p-3 shadow-xl">
      <textarea aria-label="Mensagem" placeholder="Escreva sua mensagem..." value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} rows={2} className="max-h-40 min-h-12 flex-1 bg-transparent p-2 text-sm outline-none placeholder:text-zinc-500"/>
      <Button aria-label="Enviar mensagem" disabled={!ready || busy || !text.trim()} className="h-10 w-10 rounded-xl"><ArrowUp size={19}/></Button>
    </form><p className="mt-3 text-center text-xs text-zinc-600">Enter para enviar · Shift + Enter para nova linha</p></div>
  </main>;
}
