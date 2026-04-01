import { NLResponse } from "../types";

const INTENT_COLORS: Record<string, string> = {
  ARM_SYSTEM:    "#d97706",  // amber
  DISARM_SYSTEM: "#16a34a",  // green
  ADD_USER:      "#2563eb",  // blue
  REMOVE_USER:   "#dc2626",  // red
  LIST_USERS:    "#7c3aed",  // purple
  UNKNOWN:       "#6b7280",  // gray
};

interface Props {
  result: NLResponse;
}

export function ResultDisplay({ result }: Props) {
  const color = INTENT_COLORS[result.intent] ?? "#6b7280";

  return (
    <div style={{
      border: "1px solid #e5e7eb",
      borderRadius: "0.75rem",
      padding: "1.25rem",
      marginBottom: "1rem",
      background: "#fff",
    }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1rem" }}>
        <span style={{
          padding: "0.25rem 0.75rem",
          borderRadius: "9999px",
          background: color,
          color: "#fff",
          fontWeight: 700,
          fontSize: "0.75rem",
          letterSpacing: "0.05em",
        }}>
          {result.intent}
        </span>
        <span style={{ color: "#9ca3af", fontSize: "0.75rem" }}>
          {result.correlation_id}
        </span>
      </div>

      {/* Grid */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "1rem" }}>
        <Section title="You said">
          <p style={{ fontStyle: "italic", color: "#374151" }}>"{result.original_text}"</p>
        </Section>

        <Section title="Interpreted as">
          <dl style={{ margin: 0 }}>
            {Object.entries(result.entities).map(([k, v]) => (
              <div key={k} style={{ display: "flex", gap: "0.5rem", marginBottom: "0.25rem" }}>
                <dt style={{ fontWeight: 600, color: "#6b7280", minWidth: "80px" }}>{k}</dt>
                <dd style={{ margin: 0, color: "#111827" }}>{String(v)}</dd>
              </div>
            ))}
            {Object.keys(result.entities).length === 0 && (
              <span style={{ color: "#9ca3af" }}>—</span>
            )}
          </dl>
        </Section>

        <Section title={result.api_call ?? "No API call"}>
          <pre style={{
            margin: 0,
            fontSize: "0.75rem",
            background: "#f9fafb",
            padding: "0.5rem",
            borderRadius: "0.375rem",
            overflowX: "auto",
            color: "error" in result.api_response ? "#dc2626" : "#111827",
          }}>
            {JSON.stringify(result.api_response, null, 2)}
          </pre>
        </Section>
      </div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 style={{
        margin: "0 0 0.5rem 0",
        fontSize: "0.7rem",
        fontWeight: 700,
        textTransform: "uppercase",
        letterSpacing: "0.1em",
        color: "#9ca3af",
      }}>
        {title}
      </h4>
      {children}
    </div>
  );
}
