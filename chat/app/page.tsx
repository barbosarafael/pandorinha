"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowUp, Sparkles } from "lucide-react";
import { Button } from "../components/ui/button";
import { AssistantMarkdown } from "../components/assistant-markdown.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";
import { MessageCopy } from "../components/message-copy.mjs";
import { ConversationExport } from "../components/conversation-export.mjs";
import { validTitle } from "../lib/title.mjs";
import { FIELD_LIMIT } from "../lib/demand.mjs";
import { createExecutionRequests } from "../lib/execution-requests.mjs";

type Draft = { resultado: string; fora_escopo: string; criterios: string };
const draftFields = [["resultado", "Resultado esperado"], ["fora_escopo", "Fora do escopo"], ["criterios", "Critérios de aceite (um por linha)"]] as const;
const completeDraft = (draft: Draft) => draftFields.every(([field]) => draft[field].trim());

type Message = { role: "user" | "assistant" | "agent"; text: string };
type Execution = { id?: string; running: boolean; unconfirmed?: boolean; persistenceError?: boolean; elapsedMs: number; endedAt?: number; events: { etapa: string; estado: string; rodada?: number }[]; result: null | { status: string; etapa: string; motivo: string; pr?: string; rodadas_correcao?: number; plano?: { id: string; titulo: string }[]; parecer_motivo?: string; modelos?: { papel: string; nivel: string | null; modelo: string; aplicado?: boolean; rodada?: number; task?: string }[] } };
export default function Chat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [loadFailed, setLoadFailed] = useState(false);
  const [choices, setChoices] = useState<{ id: string; title: string; updated: number }[]>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [title, setTitle] = useState("");
  const [executionKind, setExecutionKind] = useState("");
  const [questions, setQuestions] = useState<string[]>([]);
  const [demandStart, setDemandStart] = useState<number | null>(null);
  const [execution, setExecution] = useState<Execution | null>(null);
  const [executionObservedAt, setExecutionObservedAt] = useState<number | undefined>();
  const end = useRef<HTMLDivElement>(null);
  const executionRequests = useRef<ReturnType<typeof createExecutionRequests> | null>(null);
  async function loadHistory() {
    setBusy(true); setError(""); setLoadFailed(false);
    try {
      const r = await fetch("/api/chat", { cache: "no-store" });
      if (!r.ok) throw new Error(await r.text());
      const result = await r.json();
      if (Array.isArray(result)) { setMessages(result); setChoices([]); setReady(true); }
      else if (Array.isArray(result.choices)) setChoices(result.choices);
      else throw new Error("Resposta de conversa inválida.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível carregar a conversa.");
      setLoadFailed(true);
    } finally { setBusy(false); }
  }
  useEffect(() => { void loadHistory(); }, []);
  async function choose(id: string) {
    setError(""); setBusy(true);
    try {
      const response = await fetch("/api/chat", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id }) });
      if (!response.ok) throw new Error(await response.text());
      setChoices([]);
      await loadHistory();
    } catch (e) { setError(e instanceof Error ? e.message : "Não foi possível selecionar."); setLoadFailed(true); setChoices([]); }
    finally { setBusy(false); }
  }
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);
  useEffect(() => {
    if (!ready) return;
    let stopped = false;
    const requests = createExecutionRequests((data: Execution | null) => { setExecution(data); setExecutionObservedAt(Date.now()); });
    executionRequests.current = requests;
    async function update() {
      try {
        await requests.update(async () => {
          const response = await fetch("/api/execution", { cache: "no-store" });
          if (!response.ok) throw new Error(await response.text());
          return response.json();
        });
      } catch (error) { if (!stopped) setError(error instanceof Error ? error.message : "Não foi possível acompanhar a execução."); }
    }
    update();
    const timer = setInterval(update, 2000);
    return () => { stopped = true; requests.stop(); if (executionRequests.current === requests) executionRequests.current = null; clearInterval(timer); };
  }, [ready]);

  async function approve() {
    if (!draft || !completeDraft(draft) || !validTitle(title) || execution?.running || busy || executionKind !== "implementacao") return;
    setBusy(true); setError("");
    try {
      const requests = executionRequests.current;
      if (!requests) throw new Error("Acompanhamento indisponível.");
      await requests.start(async () => {
        const response = await fetch("/api/execution", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...draft, title, approved: true, kind: executionKind }) });
        if (!response.ok) throw new Error(await response.text());
        return response.json();
      });
      setDraft(null);
      setDemandStart(null);
    } catch (e) { setError(e instanceof Error ? e.message : "Não foi possível iniciar."); }
    finally { setBusy(false); }
  }

  async function send(e: FormEvent) {
    e.preventDefault();
    const value = text.trim();
    if (!value || busy || !ready) return;
    setText(""); setError(""); setBusy(true); setDraft(null); setQuestions([]);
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
  async function prepare() {
    setBusy(true); setError(""); setDraft(null); setQuestions([]); setExecutionKind("");
    try {
      const response = await fetch("/api/demand", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ messages, start: demandStart, pending: text }) });
      if (!response.ok) throw new Error(await response.text());
      const result = await response.json();
      if (result.perguntas.length) setQuestions(result.perguntas);
      else { setDraft({ resultado: result.resultado, fora_escopo: result.fora_escopo, criterios: result.criterios }); setTitle(result.titulo); }
    } catch (e) { setError(e instanceof Error ? e.message : "Não foi possível preparar a demanda."); }
    finally { setBusy(false); }
  }
  return <main className="flex h-dvh flex-col">
    <header className="flex h-16 shrink-0 items-center gap-3 border-b border-white/10 px-5 sm:px-8">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-indigo-500/20 text-indigo-300"><Sparkles size={19}/></span>
      <div><h1 className="text-sm font-semibold">Pandorinha 🐈</h1><p className="text-xs text-zinc-500">Seu espaço de conversa</p></div>
      <ConversationExport messages={messages} busy={busy} Button={Button}/>
    </header>
    <section aria-label="Conversa" className="flex-1 overflow-y-auto px-4 py-8">
      <div className="mx-auto flex max-w-3xl flex-col gap-6">
        {choices.length > 0 && <div><h2>Escolha uma conversa para recuperar</h2>{choices.map((choice) => <button key={choice.id} disabled={busy} className="my-2 block rounded border border-white/10 p-3 text-left" onClick={() => choose(choice.id)}>{choice.title} — {new Date(choice.updated).toLocaleString()}</button>)}</div>}
        {messages.length === 0 && <div className="mt-24 text-center"><Sparkles className="mx-auto mb-5 text-indigo-400" size={32}/><h2 className="text-2xl font-semibold">Olá, como posso ajudar?</h2><p className="mt-2 text-sm text-zinc-500">Comece uma conversa com o OpenCode.</p></div>}
        {messages.map((message, i) => message.text && (message.role === "agent" ? <p key={i} className="text-xs text-indigo-300">Agente acionado: {message.text}</p> : <div key={i} className={message.role === "user" ? "ml-auto max-w-[85%] rounded-2xl bg-indigo-500/20 px-4 py-3" : "min-w-0 max-w-[95%] px-1 py-2"}><p className="mb-2 text-xs font-semibold text-zinc-400">{message.role === "user" ? "Você" : "Pandorinha 🐈"}{message.role === "assistant" && <MessageCopy text={message.text} Button={Button}/>}</p>{message.role === "user" ? <p className="whitespace-pre-wrap break-words text-sm leading-7">{message.text}</p> : <AssistantMarkdown text={message.text}/>}</div>))}
        {execution && <ExecutionCard execution={execution} now={executionObservedAt}/>}
        {questions.length > 0 && <div role="status" className="rounded-xl border border-white/10 p-4 text-sm">
          <p>Esclareça na conversa antes de preparar novamente:</p>
          <ul>{questions.map((question, i) => <li key={i}>{question}</li>)}</ul>
        </div>}
        {draft !== null && <div className="rounded-xl border border-white/10 p-4 text-sm">
          <p className="block font-semibold">Confira a demanda antes de aprovar</p>
          <p>Revise e ajuste o texto; se houver dúvidas ou demandas misturadas, esclareça na conversa antes de aprovar.</p>
          <p>Esta única aprovação inicia Docker, alterações e publicação de PR. O merge permanece humano.</p>
          <p>A demanda será publicada no PR: não inclua credenciais nem dados privados.</p>
          <label htmlFor="pr-title" className="block font-semibold">Título do PR</label>
          <input id="pr-title" value={title} disabled={busy} onChange={(e) => setTitle(e.target.value)} maxLength={80} className="my-3 w-full rounded bg-black/30 p-2" />
          {!validTitle(title) && <p role="alert">Informe um título em uma linha, com até 80 caracteres.</p>}
          {draftFields.map(([field, label]) => <div key={field}>
            <label htmlFor={`demand-${field}`} className="block font-semibold">{label}</label>
            <textarea id={`demand-${field}`} value={draft[field]} disabled={busy} onChange={(e) => { setDraft({ ...draft, [field]: e.target.value }); setExecutionKind(""); }} rows={4} maxLength={FIELD_LIMIT} className="my-3 w-full rounded bg-black/30 p-2" />
          </div>)}
          {!completeDraft(draft) && <p role="alert">Preencha resultado esperado, fora do escopo e critérios de aceite.</p>}
          <p>Validação operacional sem implementação não é suportada por este fluxo; não a envie como implementação.</p>
          <label htmlFor="execution-kind">Tipo da demanda:</label>{" "}
          <select id="execution-kind" value={executionKind} disabled={busy} onChange={(e) => setExecutionKind(e.target.value)} className="my-3 rounded bg-[#191c22] p-1">
            <option value="">Selecione</option>
            <option value="implementacao">Implementação e publicação de PR</option>
            <option value="validacao">Somente validação operacional (não suportada)</option>
          </select>{" "}
          <Button onClick={approve} disabled={busy || !!execution?.running || !completeDraft(draft) || !validTitle(title) || executionKind !== "implementacao"}>Aprovar e executar</Button>
          <button className="ml-4" disabled={busy} onClick={() => setDraft(null)}>Cancelar</button>
        </div>}
        {busy && <p role="status" className="animate-pulse text-sm text-zinc-400">Processando...</p>}
        {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
        {loadFailed && <button disabled={busy} onClick={() => loadHistory()}>Tentar carregar novamente</button>}
        <div ref={end}/>
      </div>
    </section>
    <div className="px-4 pb-5"><div className="mx-auto max-w-3xl">
      <details className="mb-2 text-sm text-zinc-400">
      <summary>Selecionar início manualmente (opcional)</summary>
      <label htmlFor="demand-start" className="mr-2 text-sm text-zinc-400">Início da demanda atual:</label>
      <select id="demand-start" value={demandStart ?? ""} disabled={busy} onChange={(e) => { setDraft(null); setQuestions([]); setDemandStart(e.target.value === "" ? null : Number(e.target.value)); }} className="mb-2 max-w-full rounded bg-[#191c22] p-1 text-sm">
        <option value="">Identificação automática</option>
        {messages.map((message, i) => message.role === "user" && <option key={i} value={i}>{message.text.slice(0, 100)}</option>)}
      </select>
      </details>
      <button className="mb-2 ml-3 text-sm text-indigo-300" disabled={!ready || busy || !!execution?.running} onClick={prepare}>Preparar execução</button>
    </div><form onSubmit={send} className="mx-auto flex max-w-3xl items-end gap-3 rounded-2xl border border-white/10 bg-[#191c22] p-3 shadow-xl">
      <textarea aria-label="Mensagem" placeholder="Escreva sua mensagem..." value={text} disabled={busy} onChange={(e) => { setDraft(null); setQuestions([]); setText(e.target.value); }} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} rows={2} className="max-h-40 min-h-12 flex-1 bg-transparent p-2 text-sm outline-none placeholder:text-zinc-500"/>
      <Button aria-label="Enviar mensagem" disabled={!ready || busy || !text.trim()} className="h-10 w-10 rounded-xl"><ArrowUp size={19}/></Button>
    </form><p className="mt-3 text-center text-xs text-zinc-600">Enter para enviar · Shift + Enter para nova linha</p></div>
  </main>;
}
