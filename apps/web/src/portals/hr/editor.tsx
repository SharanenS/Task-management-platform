"use client";
import { useId, useState } from "react";
import { useRouter } from "next/navigation";
import type {
  HrEmployeeFieldsFragment,
  HrEmploymentWorkspaceQuery,
} from "@/shared/api/generated";
type Workspace = HrEmploymentWorkspaceQuery["hrWorkspace"];
type Unit = Workspace["departments"][number];
type Options = Pick<Workspace, "departments" | "jobTitles" | "managerOptions">;
export function HrEditor({
  person,
  unit,
  kind,
  data,
}: {
  person?: HrEmployeeFieldsFragment;
  unit?: Unit;
  kind?: "DEPARTMENT" | "JOB_TITLE";
  data: Options;
}) {
  const prefix = useId(),
    router = useRouter();
  const [pending, setPending] = useState(false),
    [message, setMessage] = useState(""),
    [requestId, setRequestId] = useState("");
  const action = kind
    ? unit
      ? "UNIT_UPDATE"
      : "UNIT_CREATE"
    : person
      ? "EMPLOYEE_UPDATE"
      : "EMPLOYEE_CREATE";
  const label = kind
    ? `${unit ? "Save" : "Create"} ${kind === "DEPARTMENT" ? "department" : "job title"}`
    : person
      ? "Save employment details"
      : "Create employee record";
  const select = (
    name: string,
    label: string,
    rows: { id: string; name: string; active?: boolean }[],
    current?: string | null,
    currentName?: string | null,
  ) => {
    const choices =
      current && !rows.some((r) => r.id === current)
        ? [{ id: current, name: currentName ?? "Current value" }, ...rows]
        : rows;
    return (
      <div>
        <label htmlFor={`${prefix}-${name}`}>{label}</label>
        <select
          id={`${prefix}-${name}`}
          name={name}
          defaultValue={current ?? ""}
        >
          <option value="">Not assigned</option>
          {choices
            .filter((r) => r.active !== false || r.id === current)
            .map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
                {r.active === false
                  ? " (archived; choose an active value)"
                  : ""}
              </option>
            ))}
        </select>
      </div>
    );
  };
  return (
    <form
      onChange={() => {
        setRequestId("");
        setMessage("");
      }}
      onSubmit={async (event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const id = requestId || crypto.randomUUID();
        setRequestId(id);
        setPending(true);
        setMessage("");
        try {
          const response = await fetch("/hr/employment-command", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              confirm: form.get("confirm") === "on",
              input: {
                requestId: id,
                action,
                name: String(form.get("name")),
                entityId: person?.id ?? unit?.id ?? null,
                version: person?.version ?? unit?.version ?? null,
                kind: kind ?? null,
                active: kind && unit ? form.get("active") === "on" : null,
                departmentId: kind
                  ? null
                  : String(form.get("departmentId") || "") || null,
                jobTitleId: kind
                  ? null
                  : String(form.get("jobTitleId") || "") || null,
                managerId: kind
                  ? null
                  : String(form.get("managerId") || "") || null,
              },
            }),
          });
          const value = await response.json();
          if (!response.ok)
            throw new Error(value.error || "Employment request unavailable");
          if (!kind && !person) router.push(`/hr/employees/${value.entityId}`);
          else router.refresh();
          setMessage("The employment change was saved.");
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
        <legend>{label}</legend>
        <div>
          <label htmlFor={`${prefix}-name`}>
            {kind ? "Name" : "Full name"}
          </label>
          <input
            id={`${prefix}-name`}
            name="name"
            required
            maxLength={kind ? 100 : 150}
            defaultValue={person?.displayName ?? unit?.name ?? ""}
            autoComplete="off"
          />
        </div>
        {kind ? (
          unit && (
            <label>
              <input
                type="checkbox"
                name="active"
                defaultChecked={unit.active}
              />
              Active {kind === "DEPARTMENT" ? "department" : "job title"}
            </label>
          )
        ) : (
          <>
            {select(
              "departmentId",
              "Department",
              data.departments,
              person?.departmentId,
              person?.departmentName,
            )}
            {select(
              "jobTitleId",
              "Job title",
              data.jobTitles,
              person?.jobTitleId,
              person?.jobTitleName,
            )}
            {select(
              "managerId",
              "Reports to",
              data.managerOptions
                .filter((r) => r.id !== person?.id)
                .map((r) => ({ id: r.id, name: r.displayName })),
              person?.managerId,
              person?.managerName,
            )}
          </>
        )}
        <label>
          <input type="checkbox" name="confirm" required />I confirm this
          employment change.
        </label>
        <button>{label}</button>
      </fieldset>
      {message && <p role="status">{message}</p>}
      <p>
        <button
          className="hr-secondary"
          type="button"
          onClick={() => router.refresh()}
        >
          Refresh recorded state
        </button>
      </p>
    </form>
  );
}
