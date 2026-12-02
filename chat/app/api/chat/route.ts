import { cookies } from "next/headers";
import { client, localRequest } from "../../../lib/opencode";
import { visibleMessages, chatPermissions, identity, trackDelegations } from "../../../lib/messages.mjs";
import path from "node:path";
import { resolveChat } from "../../../lib/recovery.mjs";

export const dynamic = "force-dynamic";
const cookie = "pandorinha_session";

export async function GET(request: Request) {
  if (!localRequest(request)) return new Response("Forbidden", { status: 403 });
  try {
    const api = await client();
    const jar = await cookies();
    const result = await resolveChat(api, path.resolve(process.cwd(), ".."), jar.get(cookie)?.value);
    if (result.choices) return Response.json({ choices: result.choices });
    const id = result.id;
    if (!jar.get(cookie)?.value) {
      jar.set(cookie, id, { httpOnly: true, sameSite: "strict", path: "/", maxAge: 60 * 60 * 24 * 365 });
    }
    const all = [];
    let cursor: string | undefined;
    do {
      const page = await api.message.list({ sessionID: id, ...(cursor ? { cursor } : { order: "asc" as const }), limit: 200 });
      all.push(...page.data);
      cursor = page.data.length === 200 ? page.cursor.next ?? undefined : undefined;
    } while (cursor);
    return Response.json(visibleMessages(all));
  } catch {
    return new Response("Não foi possível carregar a conversa no OpenCode.", { status: 502 });
  }
}

export async function PUT(request: Request) {
  if (!localRequest(request) || !request.headers.get("origin")) return new Response("Forbidden", { status: 403 });
  const input = await request.json().catch(() => null);
  if (typeof input?.id !== "string" || !input.id) return new Response("Conversa inválida.", { status: 400 });
  try {
    const jar = await cookies();
    if (jar.get(cookie)?.value) return new Response("Conversa já selecionada.", { status: 409 });
    const api = await client();
    const result = await resolveChat(api, path.resolve(process.cwd(), ".."), undefined, input.id);
    jar.set(cookie, result.id, { httpOnly: true, sameSite: "strict", path: "/", maxAge: 60 * 60 * 24 * 365 });
    return Response.json({ ok: true });
  } catch {
    return new Response("Não foi possível selecionar a conversa no OpenCode.", { status: 502 });
  }
}

export async function POST(request: Request) {
  if (!localRequest(request) || !request.headers.get("origin")) return new Response("Forbidden", { status: 403 });
  const id = (await cookies()).get(cookie)?.value;
  const input = await request.json().catch(() => null);
  if (!id || typeof input?.text !== "string" || !input.text.trim() || input.text.length > 20000)
    return new Response("Mensagem inválida.", { status: 400 });
  try {
    const api = await client();
    // Apply the same restrictions to existing E11 sessions before every prompt.
    await api.session.update({ sessionID: id, permissions: chatPermissions });
    await api.experimental.session.instructions.entry.put({ sessionID: id, key: "pandorinha", value: identity });
    const abort = new AbortController();
    const events = api.event.subscribe({ types: ["session.text.delta", "session.execution.succeeded", "session.execution.failed", "session.execution.interrupted", "session.tool.input.started", "session.tool.called", "experimental.job.updated"], signal: abort.signal });
    const iterator = events[Symbol.asyncIterator]();
    // Subscriptions are live-only: wait until the server confirms the subscription.
    const first = await iterator.next();
    if (first.done || first.value.type !== "server.connected") throw new Error("event stream unavailable");
    const encoder = new TextEncoder();
    const stream = new ReadableStream({
      async start(controller) {
        let closed = false;
        const finish = (message?: string) => {
          if (closed) return;
          closed = true;
          if (message) controller.enqueue(encoder.encode(JSON.stringify({ error: message }) + "\n"));
          controller.close();
          abort.abort();
        };
        const track = trackDelegations(id);
        const toolNames = new Map<string, string>();
        api.session.prompt({ sessionID: id, text: input.text }).catch(() => finish("Não foi possível enviar a mensagem."));
        try {
          for await (const event of { [Symbol.asyncIterator]: () => iterator }) {
            if (event.type === "server.connected") continue;
            const { done } = track(event);
            if (event.type === "experimental.job.updated") continue;
            if (event.data.sessionID !== id) continue;
            if (event.type === "session.text.delta") controller.enqueue(encoder.encode(JSON.stringify({ delta: event.data.delta }) + "\n"));
            else if (event.type === "session.tool.input.started") toolNames.set(event.data.id, event.data.name);
            else if (event.type === "session.tool.called" && toolNames.get(event.data.id) === "subagent" && typeof event.data.input.agent === "string")
              controller.enqueue(encoder.encode(JSON.stringify({ agent: event.data.input.agent }) + "\n"));
            else if (event.type === "session.execution.succeeded" && done) { finish(); break; }
            else if (event.type === "session.execution.failed" || event.type === "session.execution.interrupted") { finish("O OpenCode não concluiu a resposta."); break; }
          }
          finish("A conexão com o OpenCode foi interrompida.");
        } catch { finish("A conexão com o OpenCode foi interrompida."); }
      },
      cancel() { abort.abort(); },
    });
    return new Response(stream, { headers: { "Content-Type": "application/x-ndjson", "Cache-Control": "no-store" } });
  } catch {
    return new Response("Não foi possível conectar ao OpenCode.", { status: 502 });
  }
}
