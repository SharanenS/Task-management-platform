"use client";

import { useId, useState } from "react";
import { useRouter } from "next/navigation";
import type { EmployeePersonalTaskQuery } from "@/shared/api/generated";

type PersonalDetail = EmployeePersonalTaskQuery["personalTask"];
type Detail = {
  project: Pick<PersonalDetail["project"], "id" | "version">;
  version: number;
  task: Pick<PersonalDetail["task"], "id" | "progress" | "blocker">;
};
type Action = "START" | "PROGRESS" | "SUBMIT";
const labels: Record<Action, string> = {
  START: "Start my task",
  PROGRESS: "Save my progress",
  SUBMIT: "Submit completion for review",
};

export function EmployeeExecutionForm({
  detail,
  action,
}: {
  detail: Detail;
  action: Action;
}) {
  const router = useRouter();
  const formId = useId();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [requestId, setRequestId] = useState("");
  return (
    <form
      className="employee-form"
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
          const response = await fetch("/projects/review-command", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              action: "execute",
              input: {
                projectId: detail.project.id,
                projectVersion: detail.project.version,
                taskId: detail.task.id,
                version: detail.version,
                requestId: id,
                action,
                note: String(data.get("note") || "").trim(),
                progress:
                  action === "PROGRESS"
                    ? Number(data.get("progress"))
                    : (detail.task.progress ?? 0),
                blocker:
                  action === "PROGRESS"
                    ? String(data.get("blocker") || "").trim() || null
                    : detail.task.blocker,
                confirm: data.get("confirm") === "on",
              },
            }),
          });
          const result = await response.json();
          if (!response.ok)
            throw new Error(
              result.error || "Your update could not be recorded.",
            );
          // Fetch fresh task/project versions and authoritative state after every accepted command.
          router.refresh();
        } catch (error) {
          setMessage(
            error instanceof Error
              ? error.message
              : "Your update could not be recorded.",
          );
        } finally {
          setPending(false);
        }
      }}
    >
      <fieldset disabled={pending}>
        <legend>{labels[action]}</legend>
        {action === "PROGRESS" && (
          <>
            <label>
              Progress percent
              <input
                name="progress"
                type="number"
                min="0"
                max="100"
                step="1"
                defaultValue={detail.task.progress ?? 0}
                required
              />
            </label>
            <label htmlFor={`${formId}-blocker`}>Current blocker</label>
            <textarea
              id={`${formId}-blocker`}
              name="blocker"
              maxLength={2000}
              defaultValue={detail.task.blocker ?? ""}
            />
            <p>
              Clear the blocker field to record its resolution. Progress at 100%
              does not approve completion.
            </p>
          </>
        )}
        <label>
          {action === "SUBMIT" ? "Completion summary" : "Work note"}
          <textarea name="note" maxLength={8000} required />
        </label>
        {action === "SUBMIT" && (
          <p>
            Your project leader reviews this submission. Submission does not
            mark the task completed.
          </p>
        )}
        <label className="employee-confirm">
          <input name="confirm" type="checkbox" required />I confirm this{" "}
          {action === "SUBMIT" ? "completion submission" : "work update"}.
        </label>
        <button type="submit">{pending ? "Recording…" : labels[action]}</button>
      </fieldset>
      {message && (
        <p role="alert">
          {message}{" "}
          <button type="button" onClick={() => router.refresh()}>
            Refresh task
          </button>
        </p>
      )}
    </form>
  );
}
