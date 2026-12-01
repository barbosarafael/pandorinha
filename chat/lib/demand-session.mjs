export async function prepareWithSession(api, chatID, prompt, { timeoutMs = 120000 } = {}) {
  const chat = await api.session.get({ sessionID: chatID });
  const session = await api.session.create({
    location: chat.location,
    ...(chat.model ? { model: chat.model } : {}),
    ...(chat.agent ? { agent: chat.agent } : {}),
    title: "Preparação de demanda",
    permissions: [{ action: "*", resource: "*", effect: "deny" }],
  });
  const abort = new AbortController();
  let timer;
  let completed = false;
  try {
    const run = async () => {
      const events = api.event.subscribe({
        types: ["session.text.delta", "session.execution.succeeded", "session.execution.failed", "session.execution.interrupted"],
        signal: abort.signal,
      });
      const iterator = events[Symbol.asyncIterator]();
      const first = await iterator.next();
      if (abort.signal.aborted || first.done || first.value.type !== "server.connected") throw new Error("Conexão indisponível.");
      const response = (async () => {
        let text = "";
        for await (const event of { [Symbol.asyncIterator]: () => iterator }) {
          if (event.type === "server.connected" || event.data.sessionID !== session.id) continue;
          if (event.type === "session.text.delta") {
            text += event.data.delta;
            if (text.length > 100000) throw new Error("Resposta muito longa.");
          } else if (event.type === "session.execution.succeeded") {
            completed = true;
            return text;
          } else if (event.type === "session.execution.failed" || event.type === "session.execution.interrupted") {
            throw new Error("Preparação interrompida.");
          }
        }
        throw new Error("Conexão interrompida.");
      })();
      const [, text] = await Promise.all([api.session.prompt({ sessionID: session.id, text: prompt }), response]);
      return text;
    };
    return await Promise.race([
      run(),
      new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("Tempo de preparação excedido.")), timeoutMs); }),
    ]);
  } finally {
    clearTimeout(timer);
    abort.abort();
    try {
      if (!completed) await api.session.interrupt({ sessionID: session.id });
    } finally {
      await api.session.remove({ sessionID: session.id });
    }
  }
}
