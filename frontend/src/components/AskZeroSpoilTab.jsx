import React, { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Send, Trash2 } from "lucide-react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { InfoPill } from "./GlossaryModal";

const QUICK_PROMPTS = [
  "Which of our 12 Dhaka branches has the highest ৳ spoilage risk in the next 48 hours?",
  "Compare net ৳ recovered vs. written off across the network",
  "Which spoiled batches need biogas or compost pickup today?",
];

const WELCOME_MSG = {
  id: "welcome",
  role: "assistant",
  text: "Ask about 48h spoilage risk, net BDT recovered, spoiled batches for recovery pickup, reconciliation variances, or USDA FoodKeeper rules.",
  citations: [],
  provider: "",
};

const MAX_HISTORY = 40;

function makeId(prefix) {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function loadHistory(storageKey) {
  try {
    const raw = localStorage.getItem(storageKey);
    const parsed = raw ? JSON.parse(raw) : null;
    if (Array.isArray(parsed) && parsed.length > 0) return parsed;
  } catch {}
  return [WELCOME_MSG];
}

export function AskZeroSpoilTab({ onOpenGlossary }) {
  const { user } = useAuth();
  const storageKey = `zerospoil_rag_history:${user?.email || "default"}`;

  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceNote, setVoiceNote] = useState("");
  const [messages, setMessages] = useState(() => loadHistory(storageKey));

  const recognitionRef = useRef(null);
  const inFlightRef = useRef(false);
  const feedEndRef = useRef(null);

  // Persist history across dashboard tab switches, reloads, and new browser tabs
  useEffect(() => {
    try {
      localStorage.setItem(storageKey, JSON.stringify(messages.slice(-MAX_HISTORY)));
    } catch {}
  }, [messages, storageKey]);

  // Sync history when updated from another open browser tab
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key === storageKey) setMessages(loadHistory(storageKey));
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [storageKey]);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    return () => {
      recognitionRef.current?.abort?.();
    };
  }, []);

  const clearHistory = () => {
    if (inFlightRef.current) return;
    setMessages([WELCOME_MSG]);
    try {
      localStorage.removeItem(storageKey);
    } catch {}
  };

  const submitQuestion = async (qText) => {
    const clean = (qText ?? question).trim();
    if (!clean || inFlightRef.current) return;
    inFlightRef.current = true;
    setQuestion("");
    setLoading(true);

    const userId = makeId("u");
    const assistantId = makeId("a");
    setMessages((prev) => [
      ...prev,
      { id: userId, role: "user", text: clean },
      { id: assistantId, role: "assistant", text: "", citations: [], provider: "" },
    ]);

    try {
      await api.askZeroSpoilStream(clean, {
        onMeta: (meta) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, citations: meta.citations || [] } : m))
          );
        },
        onToken: (tok) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, text: m.text + tok } : m))
          );
        },
        onDone: (done) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, provider: done.provider || "" } : m))
          );
        },
      });
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId ? { ...m, text: err.message || "Unable to reach Ask ZeroSpoil backend." } : m
        )
      );
    } finally {
      inFlightRef.current = false;
      setLoading(false);
    }
  };

  const toggleVoice = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      setVoiceNote("Voice input requires Chrome or Edge.");
      return;
    }
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    if (inFlightRef.current) return;

    recognitionRef.current?.abort?.();
    setVoiceNote("");
    let handled = false;
    const rec = new SpeechRec();
    rec.lang = "en-US"; // Strictly English-only per spec
    rec.continuous = false;
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (event) => {
      if (handled) return;
      const result = event.results?.[event.resultIndex ?? 0];
      if (!result?.isFinal) return;
      const transcript = (result[0]?.transcript || "").trim();
      if (!transcript) return;
      handled = true;
      rec.stop();
      setListening(false);
      setQuestion(transcript);
      submitQuestion(transcript);
    };
    rec.onerror = () => {
      setVoiceNote("Could not capture English voice input.");
      setListening(false);
    };
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  return (
    <div className="max-w-[64rem] mx-auto glass-card rounded-2xl p-6 flex flex-col min-h-[34rem]">
      <div className="flex items-center justify-between gap-2 border-b border-stone-200 dark:border-stone-800 pb-3.5">
        <div className="flex items-center gap-2">
          <h2 className="font-display text-[1.25rem] font-semibold">Ask ZeroSpoil</h2>
          <InfoPill termKey="ask" onOpen={onOpenGlossary} label="Ask ZeroSpoil" />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[0.75rem] font-semibold px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300">
            SSE Streaming · en-US Voice
          </span>
          {messages.length > 1 && (
            <button
              type="button"
              onClick={clearHistory}
              disabled={loading}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-stone-300 dark:border-stone-700 text-[0.75rem] text-stone-600 dark:text-stone-300 hover:border-rose-400 hover:text-rose-600 disabled:opacity-50 cursor-pointer"
              title="Clear chat history"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* 3 Executive Quick-Prompt Chips */}
      <div className="flex flex-wrap gap-2 py-3.5 border-b border-stone-200/70 dark:border-stone-800/70">
        {QUICK_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => submitQuestion(p)}
            disabled={loading}
            className="text-left text-[0.75rem] px-3 py-1.5 rounded-lg border border-stone-200 dark:border-stone-700 hover:border-emerald-600 bg-white/70 dark:bg-stone-900/70 text-stone-700 dark:text-stone-300 transition-colors cursor-pointer"
          >
            {p}
          </button>
        ))}
      </div>

      {/* Conversation Feed */}
      <div className="flex-1 overflow-y-auto py-4 space-y-3.5 max-h-[24rem]">
        {messages.map((m) => (
          <div
            key={m.id || `${m.role}-${m.text.slice(0, 16)}`}
            className={`rounded-xl p-4 text-[0.8125rem] leading-relaxed ${
              m.role === "user"
                ? "ml-auto max-w-[80%] bg-emerald-700 text-white"
                : "mr-auto max-w-[92%] bg-white/85 dark:bg-stone-900/85 border border-stone-200 dark:border-stone-700 text-stone-800 dark:text-stone-100"
            }`}
          >
            <p className="whitespace-pre-line">{m.text || (loading ? "Streaming..." : "")}</p>
            {(m.citations?.length > 0 || m.provider) && (
              <div className="mt-2.5 pt-2 border-t border-stone-200 dark:border-stone-700 flex flex-wrap items-center gap-1.5">
                {(m.citations || []).map((c) => (
                  <span
                    key={c}
                    className="text-xs font-semibold px-2 py-0.5 rounded-md bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300"
                  >
                    {c}
                  </span>
                ))}
                {m.provider && (
                  <span className="ml-auto text-xs font-mono text-stone-400">
                    {m.provider}
                  </span>
                )}
              </div>
            )}
          </div>
        ))}
        <div ref={feedEndRef} />
      </div>

      {voiceNote && <p className="text-[0.75rem] text-amber-700 dark:text-amber-300 pb-1">{voiceNote}</p>}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion();
        }}
        className="mt-2 flex gap-2 pt-3 border-t border-stone-200 dark:border-stone-800"
      >
        <button
          type="button"
          onClick={toggleVoice}
          disabled={loading}
          className={`p-2.5 rounded-xl border transition-colors cursor-pointer disabled:opacity-50 ${
            listening
              ? "bg-rose-600 text-white border-rose-600"
              : "border-stone-300 dark:border-stone-700 hover:border-emerald-600"
          }`}
          title="English (en-US) voice input"
          aria-label="Toggle English voice input"
        >
          {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
        </button>
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={listening ? "Listening (English)..." : "Ask ZeroSpoil..."}
          className="flex-1 rounded-xl border border-stone-300 dark:border-stone-700 bg-white dark:bg-stone-900 px-3.5 py-2.5 text-[0.8125rem] focus:outline-none focus:border-emerald-600"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white text-[0.8125rem] font-semibold cursor-pointer"
        >
          <Send className="w-4 h-4" />
          <span>Ask</span>
        </button>
      </form>
    </div>
  );
}
