import React, { FormEvent, useMemo, useState } from "react";
import { BrainCircuit, Loader2, Send, Sparkles } from "lucide-react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

type ContextSnippet = {
  title: string;
  body: string;
};

type AskResponse = {
  answer: string;
  context: ContextSnippet[];
};

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

function App() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [context, setContext] = useState<ContextSnippet[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const canSubmit = question.trim().length > 0 && !isLoading;

  const latestAnswer = useMemo(
    () => [...messages].reverse().find((message) => message.role === "assistant"),
    [messages],
  );

  async function askQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSubmit) return;

    const nextQuestion = question.trim();
    const nextMessages: ChatMessage[] = [
      ...messages,
      { role: "user", content: nextQuestion },
    ];

    setQuestion("");
    setMessages(nextMessages);
    setIsLoading(true);
    setError("");

    try {
      const response = await fetch(`${API_URL}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: nextQuestion,
          history: messages.slice(-6),
        }),
      });

      const data = (await response.json()) as AskResponse | { detail?: string };
      if (!response.ok) {
        throw new Error("detail" in data ? data.detail : "Request failed");
      }

      setContext((data as AskResponse).context);
      setMessages([
        ...nextMessages,
        { role: "assistant", content: (data as AskResponse).answer },
      ]);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Something went wrong.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="app-shell">
      <section className="workspace">
        <header className="topbar">
          <div className="brand">
            <span className="brand-mark">
              <BrainCircuit size={24} aria-hidden="true" />
            </span>
            <div>
              <h1>Knowledge Assistant</h1>
              <p>Ask questions, retrieve context, generate focused answers.</p>
            </div>
          </div>
          <div className="status-pill">
            <Sparkles size={16} aria-hidden="true" />
            LLM ready
          </div>
        </header>

        <div className="content-grid">
          <section className="chat-panel" aria-label="Conversation">
            <div className="messages">
              {messages.length === 0 ? (
                <div className="empty-state">
                  <h2>Start with a product, policy, or project question.</h2>
                  <p>
                    The assistant will retrieve matching context and use it to
                    produce a grounded response.
                  </p>
                </div>
              ) : (
                messages.map((message, index) => (
                  <article className={`message ${message.role}`} key={index}>
                    <span>{message.role === "user" ? "You" : "Assistant"}</span>
                    <p>{message.content}</p>
                  </article>
                ))
              )}
              {isLoading && (
                <article className="message assistant">
                  <span>Assistant</span>
                  <p className="loading-line">
                    <Loader2 size={16} className="spin" aria-hidden="true" />
                    Thinking through the retrieved context...
                  </p>
                </article>
              )}
            </div>

            {error && <div className="error-banner">{error}</div>}

            <form className="ask-form" onSubmit={askQuestion}>
              <textarea
                aria-label="Question"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="What does the backend do?"
                rows={3}
              />
              <button type="submit" disabled={!canSubmit} title="Send question">
                {isLoading ? (
                  <Loader2 size={18} className="spin" aria-hidden="true" />
                ) : (
                  <Send size={18} aria-hidden="true" />
                )}
                <span>Ask</span>
              </button>
            </form>
          </section>

          <aside className="context-panel" aria-label="Retrieved context">
            <h2>Retrieved Context</h2>
            {context.length === 0 ? (
              <p className="muted">
                Context snippets will appear here after the first answer.
              </p>
            ) : (
              <div className="snippet-list">
                {context.map((snippet) => (
                  <article className="snippet" key={snippet.title}>
                    <h3>{snippet.title}</h3>
                    <p>{snippet.body}</p>
                  </article>
                ))}
              </div>
            )}
            {latestAnswer && (
              <div className="answer-summary">
                <span>Latest answer</span>
                <p>{latestAnswer.content}</p>
              </div>
            )}
          </aside>
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
