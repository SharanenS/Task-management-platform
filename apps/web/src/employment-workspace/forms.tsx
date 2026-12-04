"use client";

import { useId, useState } from "react";

import { useRouter } from "next/navigation";

import type { EmploymentCommand } from "@/shared/api/generated";

type Employee = {
  id: string;
  displayName: string;
  version: number;
  active: boolean;
};

type Unit = { id: string; name: string; active: boolean };

export function EmploymentForm({
  command = {},
  employees = [],
  departments = [],
  jobTitles = [],
  actions,
  root,
}: {
  command?: Partial<EmploymentCommand>;
  employees?: Employee[];
  departments?: Unit[];
  jobTitles?: Unit[];
  actions?: string[];
  root: string;
}) {
  const id = useId(),
    router = useRouter();

  const [pending, setPending] = useState(false),
    [message, setMessage] = useState(""),
    [requestId, setRequestId] = useState("");

  return (
    <form
      className="employment-form"
      onChange={() => {
        setRequestId("");
        setMessage("");
      }}
      onSubmit={async (event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget),
          request = requestId || crypto.randomUUID();
        setRequestId(request);
        setPending(true);
        setMessage("");

        const opening = !command.caseId,
          person = employees.find((e) => e.id === form.get("employeeId"));

        try {
          const input = {
            ...command,
            requestId: request,
            confirm: form.get("confirm") === "on",
            reason: String(form.get("reason") || ""),
            action: opening ? "OPEN" : String(form.get("action")),
          };

          if (opening) {
            Object.assign(input, {
              employeeId: person?.id,
              employeeVersion: person?.version,
              kind: String(form.get("kind")),
            });
            if (input.kind === "TRANSFER")
              Object.assign(input, {
                departmentId: String(form.get("departmentId") || "") || null,
                jobTitleId: String(form.get("jobTitleId") || "") || null,
                managerId: String(form.get("managerId") || "") || null,
              });
          }

          const response = await fetch("/employment-command", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ operation: "lifecycle", input }),
          });
          const result = await response.json();
          if (!response.ok)
            throw Error(result.error || "Employment request unavailable");

          router.refresh();
          setMessage("Employment change recorded.");
        } catch (error) {
          setMessage(
            error instanceof Error
              ? error.message
              : "Employment services unavailable",
          );
        } finally {
          setPending(false);
        }
      }}
    >
      {command.caseId ? (
        <label htmlFor={id + "action"}>
          Next action
          <select id={id + "action"} name="action" required>
            {actions?.map((action) => (
              <option key={action} value={action}>
                {
                  (
                    {
                      NOTE: "Record handover note",
                      REQUEST_ACCESS: "Request ADMIN account action",
                      RESOLVE_ACCESS: "Confirm ADMIN account action completed",
                      DECLINE_ACCESS: "Decline account request",
                      COMPLETE: "Complete employment case",
                      CANCEL: "Cancel employment case",
                    } as Record<string, string>
                  )[action]
                }
              </option>
            ))}
          </select>
        </label>
      ) : (
        <>
          <label htmlFor={id + "employee"}>
            Employee
            <select id={id + "employee"} name="employeeId" required>
              <option value="">Choose employee</option>
              {employees
                .filter((e) => e.active)
                .map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.displayName}
                  </option>
                ))}
            </select>
          </label>

          <label htmlFor={id + "kind"}>
            Workflow
            <select id={id + "kind"} name="kind">
              <option value="ONBOARDING">Onboarding</option>
              <option value="TRANSFER">Transfer</option>
              <option value="OFFBOARDING">Offboarding</option>
            </select>
          </label>

          <fieldset>
            <legend>Transfer destination (used only for transfers)</legend>
            <label>
              Department
              <select name="departmentId">
                <option value="">Not assigned</option>
                {departments
                  .filter((d) => d.active)
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Job title
              <select name="jobTitleId">
                <option value="">Not assigned</option>
                {jobTitles
                  .filter((d) => d.active)
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Reporting manager
              <select name="managerId">
                <option value="">Not assigned</option>
                {employees
                  .filter((e) => e.active)
                  .map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.displayName}
                    </option>
                  ))}
              </select>
            </label>
          </fieldset>
        </>
      )}

      <label htmlFor={id + "reason"}>
        Reason or handover note
        <textarea id={id + "reason"} name="reason" required maxLength={1000} />
      </label>

      <label className="employment-confirm">
        <input type="checkbox" name="confirm" required />I confirm this
        employment change.
      </label>

      <button disabled={pending}>
        {pending
          ? "Recording…"
          : command.caseId
            ? "Record case action"
            : "Open employment case"}
      </button>

      <p role="status" aria-live="polite">
        {message}
      </p>
      <a href={root}>Refresh current records</a>
    </form>
  );
}

export function OwnershipForm({
  projectId,
  version,
  candidates,
  root,
}: {
  projectId: string;
  version: number;
  candidates: { accountId: string; displayName: string; role: string }[];
  root: string;
}) {
  const router = useRouter(),
    id = useId();
  const [pending, setPending] = useState(false),
    [message, setMessage] = useState(""),
    [requestId, setRequestId] = useState("");

  return (
    <form
      className="employment-form"
      onChange={() => {
        setRequestId("");
        setMessage("");
      }}
      onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget),
          request = requestId || crypto.randomUUID();
        setRequestId(request);
        setPending(true);
        setMessage("");
        try {
          const response = await fetch("/employment-command", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              operation: "handover",
              input: {
                projectId,
                version,
                requestId: request,
                accountId: data.get("accountId"),
                reason: data.get("reason"),
                confirm: data.get("confirm") === "on",
              },
            }),
          });
          const result = await response.json();
          if (!response.ok) throw Error(result.error || "Handover unavailable");
          router.push(root);
        } catch (error) {
          setMessage(
            error instanceof Error ? error.message : "Handover unavailable",
          );
        } finally {
          setPending(false);
        }
      }}
    >
      <label htmlFor={id + "owner"}>
        New project owner
        <select id={id + "owner"} name="accountId" required>
          <option value="">Choose active owner</option>
          {candidates.map((c) => (
            <option key={c.accountId} value={c.accountId}>
              {c.displayName} · {c.role}
            </option>
          ))}
        </select>
      </label>

      <label htmlFor={id + "reason"}>
        Handover reason
        <textarea id={id + "reason"} name="reason" required maxLength={1000} />
      </label>

      <label className="employment-confirm">
        <input type="checkbox" name="confirm" required />I confirm this
        ownership transfer.
      </label>

      <button disabled={pending}>
        {pending ? "Transferring…" : "Transfer project ownership"}
      </button>
      <p role="status">{message}</p>
    </form>
  );
}
