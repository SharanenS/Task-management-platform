export function CoordinationResponse({ value }: { value: string }) {
  let fields: [string, string][];
  try {
    const payload = JSON.parse(value) as Record<string, unknown>;
    const labels: Record<string, string> = {
      progress: "Progress",
      blockers: "Blockers",
      next_steps: "Next steps",
      decision: "Meeting response",
      alternative_time: "Proposed alternative time",
      reason: "Reason",
    };
    fields = Object.entries(labels).flatMap(([key, label]) =>
      typeof payload[key] === "string"
        ? [
            [
              label,
              key === "decision"
                ? payload[key] === "ACCEPT"
                  ? "Accepted scheduled time"
                  : "Alternative time proposed"
                : payload[key],
            ] as [string, string],
          ]
        : [],
    );
  } catch {
    fields = [];
  }
  return fields.length ? (
    <dl className="employee-facts">
      {fields.map(([label, text]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd className="employee-copy">{text}</dd>
        </div>
      ))}
    </dl>
  ) : (
    <p>Recorded response unavailable.</p>
  );
}
