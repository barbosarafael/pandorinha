export function visibleMessages(messages) {
  return messages.flatMap((message) => {
    if (message.type === "user") return [{ role: "user", text: message.text }];
    if (message.type === "assistant") {
      const text = message.content.filter((part) => part.type === "text").map((part) => part.text).join("");
      return text ? [{ role: "assistant", text }] : [];
    }
    return [];
  });
}
