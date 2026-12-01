import "./globals.css";
import type { ReactNode } from "react";

export const metadata = { title: "Pandorinha 🐈", description: "Seu espaço de conversa" };
export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="pt-BR"><body>{children}</body></html>;
}
