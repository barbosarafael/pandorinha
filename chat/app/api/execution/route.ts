import { cookies } from "next/headers";
import { localRequest } from "../../../lib/opencode";
import { execution } from "../../../lib/execution.mjs";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET(request: Request) {
  if (!localRequest(request)) return new Response("Forbidden", { status: 403 });
  const session = (await cookies()).get("pandorinha_session")?.value;
  if (!session) return new Response("Sessão inválida.", { status: 401 });
  return Response.json(execution.get(session));
}

export async function POST(request: Request) {
  if (!localRequest(request) || !request.headers.get("origin")) return new Response("Forbidden", { status: 403 });
  const session = (await cookies()).get("pandorinha_session")?.value;
  if (!session) return new Response("Sessão inválida.", { status: 401 });
  const input = await request.json().catch(() => null);
  try {
    await execution.start(session, input);
    return Response.json(execution.get(session), { status: 202 });
  } catch (error) {
    return new Response(error instanceof Error ? error.message : "Não foi possível iniciar.", { status: 400 });
  }
}
