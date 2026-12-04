"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";

export function ExportForm({
  kind,
  projectId,
  root,
}: {
  kind: string;
  projectId?: string;
  root: string;
}) {
  const requestId = useRef("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const router = useRouter();
  return (
    <form
      aria-label="Queue CSV report"
      onSubmit={async (event) => {
        event.preventDefault();
        if (busy) return;
        const form = new FormData(event.currentTarget);
        if (form.get("confirm") !== "on") {
          setMessage("Confirm this export first.");
          return;
        }
        setBusy(true);
        setMessage("");
        requestId.current ||= crypto.randomUUID();
        try {
          const response = await fetch("/reports/request", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              requestId: requestId.current,
              kind,
              projectId: projectId ?? null,
              confirm: true,
            }),
          });
          if (!response.ok) {
            setMessage(
              "Report could not be queued. Check current access and refresh before retrying.",
            );
            return;
          }
          const result = await response.json();
          requestId.current = "";
          router.push(
            `${root}?${new URLSearchParams({ kind, queued: result.id })}`,
          );
        } catch {
          setMessage(
            "Report service unavailable. Refresh the request list to check the recorded outcome.",
          );
        } finally {
          setBusy(false);
        }
      }}
    >
      <p>
        Generate a private CSV snapshot in the background. Access is checked
        again before download. Downloads expire after 24 hours.
      </p>
      <label>
        <input type="checkbox" name="confirm" required /> I confirm this report
        export.
      </label>
      <button disabled={busy}>{busy ? "Queueing…" : "Queue CSV report"}</button>
      {message && <p role="alert">{message}</p>}
    </form>
  );
}
