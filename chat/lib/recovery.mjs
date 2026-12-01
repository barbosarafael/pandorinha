import { chatPermissions } from "./messages.mjs";

// A convention between trusted local clients, not an authentication mechanism.
export const marker = Object.freeze({ "pandorinha.origin": "chat-v1" });

export async function candidates(api, directory) {
  const location = await api.location.get({ location: { directory } });
  if (location.directory !== directory || !location.project?.id) throw new Error("Localização inválida");
  const found = [];
  const seen = new Set();
  let cursor;
  do {
    const page = await api.session.list({ directory, project: location.project.id, limit: 200, ...(cursor ? { cursor } : {}) });
    if (!Array.isArray(page.data) || !page.cursor) throw new Error("Listagem inválida");
    for (const s of page.data) {
      if (s.projectID === location.project.id && s.location?.directory === directory &&
          !s.parentID && !s.fork && !s.time?.archived && s.title !== "Preparação de demanda" &&
          s.metadata?.["pandorinha.origin"] === marker["pandorinha.origin"]) found.push(s);
    }
    if (!page.data.length || !page.cursor.next) break;
    cursor = page.cursor.next;
    if (seen.has(cursor)) throw new Error("Cursor inválido");
    seen.add(cursor);
  } while (true);
  return found;
}

export async function resolveChat(api, directory, cookie, selected) {
  if (cookie) return { id: cookie };
  const choices = await candidates(api, directory);
  if (selected) {
    if (!choices.some((s) => s.id === selected)) throw new Error("Conversa inválida");
    return { id: selected };
  }
  if (choices.length === 1) return { id: choices[0].id };
  if (choices.length > 1) return { choices: choices.map((s) => ({ id: s.id, title: s.title || "Conversa", updated: s.time.updated })) };
  const created = await api.session.create({ location: { directory }, title: "Pandorinha Chat", metadata: marker, permissions: chatPermissions });
  return { id: created.id };
}
