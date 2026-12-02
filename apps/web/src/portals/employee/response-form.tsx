"use client";

import { useId, useState } from "react";
import { useRouter } from "next/navigation";
import type { CoordinationFieldsFragment } from "@/shared/api/generated";

export function CoordinationResponseForm({
  projectId,
  record,
  acknowledgeOnly = false,
}: {
  projectId: string;
  record: Pick<CoordinationFieldsFragment, "id" | "kind" | "version">;
  acknowledgeOnly?: boolean;
}) {
  const prefix = useId(),
    router = useRouter();
  const [pending, setPending] = useState(false),
    [message, setMessage] = useState("");
  const [requestId, setRequestId] = useState(""),
    [decision, setDecision] = useState("ACCEPT");
  const field = (name: string, label: string) => (
    <div>
      <label htmlFor={`${prefix}-${name}`}>{label}</label>
      <textarea
        id={`${prefix}-${name}`}
        name={name}
        required
        maxLength={2000}
      />
    </div>
  );
  return (
    <form
      className="employee-execution"
      onChange={() => {
        setRequestId("");
        setMessage("");
      }}
      onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const id = requestId || crypto.randomUUID();
        setRequestId(id);
        setPending(true);
        setMessage("");
        try {
          const payload = acknowledgeOnly
            ? {}
            : record.kind === "UPDATE"
              ? {
                  progress: String(data.get("progress")),
                  blockers: String(data.get("blockers")),
                  nextSteps: String(data.get("next_steps")),
                }
              : decision === "ACCEPT"
                ? { decision }
                : {
                    decision,
                    alternativeTime: new Date(
                      String(data.get("time")),
                    ).toISOString(),
                    reason: String(data.get("reason")),
                  };
          const response = await fetch("/employee/coordination-command", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              action: acknowledgeOnly ? "ACKNOWLEDGE" : "RESPOND",
              projectId,
              recordId: record.id,
              version: record.version,
              requestId: id,
              payload,
              confirm: data.get("confirm") === "on",
            }),
          });
          if (!response.ok)
            throw new Error(
              "Response not confirmed. Refresh to check the recorded result before retrying.",
            );
          router.refresh();
        } catch (error) {
          setMessage(
            error instanceof Error ? error.message : "Response unavailable",
          );
        } finally {
          setPending(false);
        }
      }}
    >
      <fieldset disabled={pending}>
        <legend>Respond to this request</legend>
        {!acknowledgeOnly &&
          (record.kind === "UPDATE" ? (
            <>
              {field("progress", "Progress update")}
              {field("blockers", "Blockers or none")}
              {field("next_steps", "Next steps")}
            </>
          ) : (
            <>
              <label htmlFor={`${prefix}-decision`}>Meeting response</label>
              <select
                id={`${prefix}-decision`}
                value={decision}
                onChange={(e) => setDecision(e.target.value)}
              >
                <option value="ACCEPT">Accept scheduled time</option>
                <option value="ALTERNATIVE">Propose an alternative time</option>
              </select>
              {decision === "ALTERNATIVE" && (
                <>
                  <label htmlFor={`${prefix}-time`}>
                    Alternative time (your local time)
                  </label>
                  <input
                    id={`${prefix}-time`}
                    name="time"
                    type="datetime-local"
                    required
                  />
                  {field("reason", "Reason for alternative")}
                </>
              )}
            </>
          ))}
        <label>
          <input name="confirm" type="checkbox" required />I confirm this
          acknowledgement or response.
        </label>
        <button>
          {acknowledgeOnly ? "Acknowledge request" : "Submit response"}
        </button>
      </fieldset>
      {message && <p role="alert">{message}</p>}
    </form>
  );
}
