import React, { useState } from "react";

const EXAMPLES = [
  "arm the system",
  "please activate the alarm to stay mode",
  "turn off the alarm now",
  "add user John with pin 4321",
  "add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am",
  "remove user John",
  "show me all users",
  "My mother-in-law is coming to stay for the weekend, make sure she can arm and disarm our system using passcode 1234",
  "sesame open",
];

interface Props {
  onSubmit: (text: string) => void;
  loading: boolean;
}

export function CommandInput({ onSubmit, loading }: Props) {
  const [text, setText] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (text.trim()) {
      onSubmit(text.trim());
    }
  };

  return (
    <div style={{ marginBottom: "1.5rem" }}>
      <form onSubmit={handleSubmit} style={{ display: "flex", gap: "0.5rem" }}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type a security command..."
          disabled={loading}
          style={{
            flex: 1,
            padding: "0.75rem 1rem",
            fontSize: "1rem",
            border: "1px solid #d1d5db",
            borderRadius: "0.5rem",
            outline: "none",
          }}
        />
        <button
          type="submit"
          disabled={loading || !text.trim()}
          style={{
            padding: "0.75rem 1.5rem",
            background: loading ? "#9ca3af" : "#1d4ed8",
            color: "#fff",
            border: "none",
            borderRadius: "0.5rem",
            cursor: loading ? "not-allowed" : "pointer",
            fontWeight: 600,
            fontSize: "1rem",
          }}
        >
          {loading ? "Sending…" : "Send"}
        </button>
      </form>

      <div style={{ marginTop: "0.75rem", display: "flex", flexWrap: "wrap", gap: "0.4rem" }}>
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            onClick={() => setText(ex)}
            style={{
              padding: "0.25rem 0.6rem",
              fontSize: "0.75rem",
              background: "#f3f4f6",
              border: "1px solid #e5e7eb",
              borderRadius: "9999px",
              cursor: "pointer",
              color: "#374151",
              maxWidth: "260px",
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
            title={ex}
          >
            {ex}
          </button>
        ))}
      </div>
    </div>
  );
}
