/** @type {Array<{action: string, resource: string, effect: "allow" | "deny" | "ask"}>} */
export const chatPermissions = [
  { action: "*", resource: "*", effect: "deny" },
  ...["read", "glob", "grep"].map((action) => ({ action, resource: "*", effect: "allow" })),
  { action: "read", resource: "*.env", effect: "deny" },
  { action: "read", resource: "*.env.*", effect: "deny" },
  ...["planner", "architect", "tdd-guide", "code-reviewer"].map((resource) => ({ action: "subagent", resource, effect: "allow" })),
  ...["tdd-workflow", "verification-loop"].map((resource) => ({ action: "skill", resource, effect: "allow" })),
];

export const identity = `Você é Pandorinha, assistente pessoal do usuário. Converse naturalmente, esclareça dúvidas e ajude a definir demandas concretas. Consulte os agentes ECC e skills disponíveis quando pertinentes ou solicitados, sem acrescentar requisitos ao escopo aprovado; preserve gates obrigatórios. Não implemente demandas, não altere arquivos e não execute comandos. O fluxo de execução é apenas para implementação e publicação de PR; validação operacional sem implementação não é suportada. Não transforme validações em implementação. Quando o usuário desejar implementar uma demanda, ajude-o a definir o texto e informe que ele deve usar "Preparar execução" no Chat, conferir a demanda, escolher implementação e aprová-la uma única vez. Não afirme que a execução começou sem evidência. Ao delegar, informe ao subagente que deve somente consultar e planejar, sem alterações.`;

export function agentFromToolCall(part) {
  const agent = part?.name === "subagent" && part?.state?.input?.agent;
  return typeof agent === "string" && agent.trim() ? agent : null;
}

export function trackDelegations(sessionID) {
  const pending = new Set();
  return (event) => {
    if (event.type === "experimental.job.updated") {
      const job = event.data.info;
      if (job.kind === "subagent" && job.sessionID === sessionID) {
        if (job.status === "running") pending.add(job.id);
        else pending.delete(job.id);
      }
    }
    return { done: event.type === "session.execution.succeeded" && event.data.sessionID === sessionID && pending.size === 0 };
  };
}

export function visibleMessages(messages) {
  return messages.flatMap((message) => {
    if (message.type === "user") return [{ role: "user", text: message.text }];
    if (message.type === "assistant") {
      return message.content.flatMap((part) => {
        if (part.type === "text" && part.text) return [{ role: "assistant", text: part.text }];
        const agent = agentFromToolCall(part);
        return agent ? [{ role: "agent", text: agent }] : [];
      });
    }
    return [];
  });
}
