import "server-only";
import { OpenCode } from "@opencode/client";
import { Service } from "@opencode/client/service";

export async function client() {
  const endpoint = await Service.ensure({ version: (v) => v === "2.4.3" });
  return OpenCode.make({ baseUrl: endpoint.url, headers: Service.headers(endpoint) });
}

export function localRequest(request: Request) {
  const url = new URL(request.url);
  const host = request.headers.get("host");
  const origin = request.headers.get("origin");
  return (host === `127.0.0.1:${url.port}` || host === `localhost:${url.port}`) &&
    (!origin || origin === `${url.protocol}//${host}`);
}
