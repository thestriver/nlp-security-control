import { useState } from "react";
import { CommandInput } from "./components/CommandInput";
import { ResultDisplay } from "./components/ResultDisplay";
import { NLResponse } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8080";

export default function App() {
  const [history, setHistory] = useState<NLResponse[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (text: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/nl/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.error ?? `HTTP ${res.status}`);
      }
      const data: NLResponse = await res.json();
      setHistory((prev: NLResponse[]) => [data, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      maxWidth: "1100px",
      margin: "0 auto",
      padding: "2rem 1rem",
      fontFamily: "system-ui, -apple-system, sans-serif",
    }}>
      <header style={{ marginBottom: "2rem" }}>
        <h1 style={{ margin: 0, fontSize: "1.75rem", fontWeight: 800, color: "#111827" }}>
          Security Control
        </h1>
        <p style={{ margin: "0.25rem 0 0", color: "#6b7280" }}>
          Type a natural language command to control the security system.
        </p>
      </header>

      <CommandInput onSubmit={handleSubmit} loading={loading} />

      {error && (
        <div style={{
          padding: "0.75rem 1rem",
          background: "#fef2f2",
          border: "1px solid #fca5a5",
          borderRadius: "0.5rem",
          color: "#dc2626",
          marginBottom: "1rem",
        }}>
          {error}
        </div>
      )}

      {history.length === 0 && !loading && (
        <p style={{ color: "#9ca3af", textAlign: "center", marginTop: "3rem" }}>
          No commands yet. Try one of the examples above.
        </p>
      )}

      {history.map((item) => (
        <ResultDisplay key={item.correlation_id} result={item} />
      ))}
    </div>
  );
}
