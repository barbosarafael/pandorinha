import { cookies } from "next/headers";
import { client, localRequest } from "../../../lib/opencode";
import { prepareDemand, parsePreparation } from "../../../lib/demand.mjs";
import { prepareWithSession } from "../../../lib/demand-session.mjs";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  if (!localRequest(request) || !request.headers.get("origin")) return new Response("Forbidden", { status: 403 });
  const sessionID = (await cookies()).get("pandorinha_session")?.value;
  if (!sessionID) return new Response("Sessão inválida.", { status: 401 });
  const input = await request.json().catch(() => null);
  if (!Array.isArray(input?.messages) || input.messages.length > 1000 ||
      typeof input.pending !== "string" || input.pending.length > 20000 ||
      input.messages.some((m: unknown) => !m || typeof m !== "object" ||
        !["user", "assistant", "agent"].includes((m as { role: string }).role) ||
        typeof (m as { text: unknown }).text !== "string" || (m as { text: string }).text.length > 20000))
    return new Response("Contexto inválido.", { status: 400 });
  try {
    const prompt = prepareDemand(input.messages, input.start, input.pending);
    if (prompt.length > 100000) return new Response("Contexto muito longo.", { status: 400 });
    const api = await client();
    const result = await prepareWithSession(api, sessionID, prompt);
    return Response.json(parsePreparation(result));
  } catch {
    return new Response("Não foi possível preparar a demanda; esclareça a conversa ou tente novamente.", { status: 502 });
  }
}
