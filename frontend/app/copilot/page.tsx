"use client";

import React, { useState } from "react";
import { Bot, Send } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  provider?: string;
  citations?: string[];
}

const SUGGESTED = [
  "Why was this supplier selected?",
  "Why was 6205-ZZ rejected?",
  "How much downtime has accumulated?",
  "What happens if a supplier cancels?",
  "Which factories have compatible shareable stock?",
  "Which approvals are pending?",
];

export default function CopilotPage() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatTurn[]>([
    {
      role: "assistant",
      text: "Hello! I am SpareLink Recovery Copilot. Ask me about incident SL-001, supplier selection, rejected candidates, approvals, or financial impact. Every response is grounded in authorized database records.",
      provider: "deterministic_grounded",
      citations: ["SL-001"],
    },
  ]);
  const [loading, setLoading] = useState(false);

  async function sendQuestion(q: string) {
    if (!q.trim()) return;
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setQuestion("");
    setLoading(true);
    try {
      const res = await apiFetch<{ answer: string; provider: string; citations: string[] }>("/api/copilot/query", {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      setMessages((prev) => [...prev, { role: "assistant", text: res.answer, provider: res.provider, citations: res.citations }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", text: `Error: ${(err as Error).message}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AppShell>
      <div className="max-w-4xl mx-auto space-y-5">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Bot className="w-6 h-6 text-blue-400" />
            SpareLink Recovery Copilot
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Grounded conversational assistant citing actual incident & recovery plan records. Cannot invent stock or approve purchases.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {SUGGESTED.map((s) => (
            <button key={s} onClick={() => sendQuestion(s)} className="px-2.5 py-1.5 rounded-lg border border-[#1E304F] bg-[#111C2E] hover:border-blue-500 text-xs">
              {s}
            </button>
          ))}
        </div>

        <div className="cmd-card p-5 space-y-4 min-h-[360px] max-h-[480px] overflow-y-auto">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
              <div
                className={`max-w-[85%] rounded-xl px-4 py-3 text-xs whitespace-pre-wrap leading-relaxed ${
                  m.role === "user" ? "bg-blue-600 text-white" : "bg-[#0B1220] border border-[#1E304F] text-slate-200"
                }`}
              >
                {m.text}
                {m.citations && m.citations.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-[#1E304F] flex items-center gap-1.5 flex-wrap">
                    <span className="text-[10px] text-slate-400">Records:</span>
                    {m.citations.map((c) => (
                      <span key={c} className="px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 font-mono text-[10px]">{c}</span>
                    ))}
                    {m.provider && <span className="text-[10px] text-slate-500 ml-auto">{m.provider}</span>}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && <div className="text-xs text-slate-400 animate-pulse">Querying authorized recovery records...</div>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(question);
          }}
          className="flex gap-2"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask Recovery Copilot about SL-001, approvals, or backup plans..."
            className="flex-1 rounded-xl border border-[#1E304F] bg-[#111C2E] px-4 py-2.5 text-sm text-white"
          />
          <button type="submit" disabled={loading} className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold flex items-center gap-1.5">
            <Send className="w-4 h-4" /> Ask
          </button>
        </form>
      </div>
    </AppShell>
  );
}
