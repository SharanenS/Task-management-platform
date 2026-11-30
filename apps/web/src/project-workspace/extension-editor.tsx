"use client";

import { useState } from "react";

type Props = {
  action: "request" | "assess" | "decide";
  projectId: string;
  projectVersion: number;
  version: number;
  taskId?: string;
  extensionId?: string;
  assessmentId?: string | null;
  own?: boolean;
  owner?: boolean;
  escalationId?: string | null;
  escalationVersion?: number | null;
};

export function ExtensionEditor(props: Props) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [requestId, setRequestId] = useState("");
  const [outcome, setOutcome] = useState("APPROVE");
  const [previewId, setPreviewId] = useState<string | null>(null);
  const labels = {
    request: "Request additional working days",
    assess: "Assess extension impact",
    decide: "Record extension decision",
  };
  const ownApproval = props.own && outcome === "APPROVE";
  async function command(action: string, input: unknown) {
    const response = await fetch("/projects/extension-command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, input }),
    });
    const value = await response.json();
    if (!response.ok) throw new Error(value.error || "Request unavailable");
    return value;
  }
  return (
    <form
      className="coordination-form"
      onChange={() => {
        setRequestId("");
        setMessage("");
        setPreviewId(null);
      }}
      onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const id = requestId || crypto.randomUUID();
        setRequestId(id);
        setPending(true);
        setMessage("");
        try {
          const shared = {
            projectId: props.projectId,
            projectVersion: props.projectVersion,
            version: props.version,
            reason: String(data.get("reason")),
            confirm: data.get("confirm") === "on",
          };
          if (props.action === "request") {
            await command("request", {
              ...shared,
              taskId: props.taskId,
              requestId: id,
              days: Number(data.get("days")),
            });
          } else if (props.action === "assess") {
            await command("assess", {
              ...shared,
              extensionId: props.extensionId,
              affectedTeam: String(data.get("team")),
            });
          } else {
            await command("decide", {
              ...shared,
              extensionId: props.extensionId,
              assessmentId: props.assessmentId,
              requestId: id,
              outcome,
              selfConfirm: ownApproval && data.get("selfConfirm") === "on",
              ownerPreviewId: outcome === "REVISE_DEADLINE" ? previewId : null,
            });
          }
          window.location.reload();
        } catch (error) {
          setMessage(
            error instanceof Error ? error.message : "Request unavailable",
          );
        } finally {
          setPending(false);
        }
      }}
    >
      <fieldset disabled={pending}>
        <legend>{labels[props.action]}</legend>
        {props.action === "request" && (
          <label>
            Additional working days
            <input
              name="days"
              type="number"
              min="1"
              max="3660"
              step="1"
              required
            />
          </label>
        )}
        {props.action === "assess" && (
          <label>
            Affected team context
            <input name="team" maxLength={300} required />
          </label>
        )}
        {props.action === "decide" && (
          <>
            <label>
              Decision
              <select
                value={outcome}
                onChange={(e) => setOutcome(e.target.value)}
              >
                <option value="APPROVE">
                  Approve within the current project deadline
                </option>
                {props.owner && (
                  <>
                    <option value="REVISE_DEADLINE">
                      Revise project deadline and approve
                    </option>
                    <option value="ACCEPT_FORECAST_LATE">
                      Keep project deadline and accept forecast late
                    </option>
                    <option value="REQUEST_REPLAN">
                      Reject extension and request a revised plan
                    </option>
                  </>
                )}
              </select>
            </label>
            {outcome === "REVISE_DEADLINE" && (
              <>
                <label>
                  Proposed project deadline
                  <input name="deadlineDate" type="date" required />
                </label>
                <button
                  type="button"
                  disabled={!props.escalationId || pending}
                  onClick={async (event) => {
                    const data = new FormData(event.currentTarget.form!);
                    setPending(true);
                    setMessage("");
                    try {
                      const preview = await command("owner-preview", {
                        projectId: props.projectId,
                        escalationId: props.escalationId,
                        version: props.escalationVersion,
                        deadlineDate: String(data.get("deadlineDate")),
                      });
                      setPreviewId(preview.id);
                      setMessage(
                        `Deadline preview: ${preview.deadlineLocal}. Forecast: ${preview.forecastAt}. Original commitment stays retained.`,
                      );
                    } catch (error) {
                      setMessage(
                        error instanceof Error
                          ? error.message
                          : "Preview unavailable",
                      );
                    } finally {
                      setPending(false);
                    }
                  }}
                >
                  Preview project deadline
                </button>
              </>
            )}
            {ownApproval && (
              <label className="calendar-confirm">
                <input type="checkbox" name="selfConfirm" required />I
                explicitly approve my own extension. Record this as
                self-approval.
              </label>
            )}
          </>
        )}
        <label>
          {props.action === "assess" ? "Assessment follow-up reason" : "Reason"}
          <textarea name="reason" required maxLength={2000} />
        </label>
        <label className="calendar-confirm">
          <input type="checkbox" name="confirm" required />I reviewed this
          request and its impact and confirm this action.
        </label>
        <button
          type="submit"
          disabled={
            pending ||
            (props.action === "decide" &&
              outcome === "REVISE_DEADLINE" &&
              !previewId)
          }
        >
          {pending ? "Recording…" : labels[props.action]}
        </button>
      </fieldset>
      {message && <p role="status">{message}</p>}
    </form>
  );
}
