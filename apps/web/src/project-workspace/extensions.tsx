import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import {
  administrationRequest,
  ProjectChangeRejected,
} from "@/shared/api/account-administration";
import { AccountDenied } from "@/shared/api/account-entry";
import {
  ProjectExtensionsDocument,
  ProjectReviewsDocument,
} from "@/shared/api/generated";
import { requireProjectViewer } from "./server";
import { scheduleTime } from "./schedule-time";
import { ExtensionEditor } from "./extension-editor";

type Point = { id: string; due_at: string | null; issue: string | null };
function Impact({
  value,
  timezone,
  titles,
}: {
  value: string;
  timezone: string;
  titles: Record<string, string>;
}) {
  let snapshot: {
    before: { tasks: Point[] };
    after: { forecast_at: string | null; tasks: Point[] };
  };
  try {
    snapshot = JSON.parse(value);
    if (
      !Array.isArray(snapshot.before.tasks) ||
      !Array.isArray(snapshot.after.tasks)
    )
      throw new Error();
  } catch {
    return <p>Recorded impact is unavailable. Assess again before deciding.</p>;
  }
  const impact = snapshot.after;
  const before = new Map(snapshot.before.tasks.map((t) => [t.id, t]));
  return (
    <details>
      <summary>Recorded dependency impact</summary>
      <p>
        {impact.forecast_at
          ? `Proposed forecast: ${scheduleTime(impact.forecast_at, timezone)}`
          : "Forecast unassessed. No approval can be inferred."}
      </p>
      <p>
        {impact.tasks.length} task paths assessed. Capacity is not guaranteed.
        These are proposed dates until a decision approves them.
      </p>
      <ul>
        {impact.tasks
          .filter((t) => t.due_at !== before.get(t.id)?.due_at)
          .map((t) => (
            <li key={t.id}>
              {titles[t.id] || "Another affected task"}:{" "}
              {before.get(t.id)?.due_at
                ? scheduleTime(before.get(t.id)!.due_at!, timezone)
                : "Unknown"}{" "}
              → {t.due_at ? scheduleTime(t.due_at, timezone) : "Unknown"}
            </li>
          ))}
      </ul>
      {impact.tasks.some((t) => t.issue) && (
        <p>
          At least one path needs follow-up. Missing plans, ineligible
          assignees, past finishes or started paths can prevent a known
          forecast.
        </p>
      )}
    </details>
  );
}

export async function ProjectExtensions({
  id,
  page = "0",
}: {
  id: string;
  page?: string;
}) {
  const { session, root } = await requireProjectViewer();
  const current =
    /^\d{1,5}$/.test(page) && Number(page) <= 10000 ? Number(page) : 0;
  let workspace, work;
  try {
    workspace = (
      await administrationRequest(session, ProjectExtensionsDocument, {
        id,
        page: current,
      })
    ).projectExtensions;
    work = (
      await administrationRequest(session, ProjectReviewsDocument, {
        id,
        page: current,
      })
    ).projectReviews;
  } catch (error) {
    if (error instanceof AccountDenied) redirect("/access-denied");
    if (
      error instanceof ProjectChangeRejected &&
      error.reason === "project_not_found"
    )
      notFound();
    return (
      <>
        <h1>Extension requests</h1>
        <p role="alert">
          Extension services are unavailable. Please try again later.
        </p>
      </>
    );
  }
  const shared = { projectId: id, projectVersion: workspace.project.version };
  return (
    <>
      <p className="project-eyebrow">PROJECT EXTENSIONS</p>
      <h1>{workspace.project.name}</h1>
      <h2>Extension requests and decisions</h2>
      <p>
        Requests remain pending until assessment and decision finish. Requesting
        does not change dates or stop progress. Unknown impact cannot authorize
        approval.
      </p>
      <p>
        Current project approval:{" "}
        {scheduleTime(workspace.currentDeadline, workspace.project.timezone)}.
        Times use {workspace.project.timezone}.
      </p>
      <p>
        <Link href={`${root}/${id}/schedule`}>Task schedule</Link>
        {" · "}
        <Link href={`${root}/${id}/reviews`}>
          Completion reviews and my work
        </Link>
        {workspace.isOwner && (
          <>
            {" · "}
            <Link href={`${root}/${id}/oversight`}>
              Owner decisions and absence records
            </Link>
          </>
        )}
      </p>
      {workspace.isLeader && (
        <section>
          <h2>My extension requests</h2>
          <p>
            Additional days extend the task’s currently approved working-day
            duration. A dependency preview is required before approval.
          </p>
          {work.tasks
            .filter(
              (t) =>
                t.own &&
                t.canAct &&
                ["PENDING", "IN_PROGRESS"].includes(t.status),
            )
            .map((t) => (
              <article className="project-panel" key={t.id}>
                <h3>{t.title}</h3>
                <ExtensionEditor
                  action="request"
                  {...shared}
                  taskId={t.id}
                  version={t.version}
                />
              </article>
            ))}
        </section>
      )}
      <h2>Assessment queue and decision history</h2>
      {!workspace.requests.length && (
        <p>No accessible extension requests on this page.</p>
      )}
      {workspace.requests.map((row) => (
        <article className="project-panel" key={row.id}>
          <h3>{row.title}</h3>
          <p>
            {row.status.replaceAll("_", " ")} · {row.assigneeName} · {row.days}{" "}
            additional working days
          </p>
          <p className="project-objectives">{row.reason}</p>
          <p>
            Requested {scheduleTime(row.createdAt, workspace.project.timezone)}
          </p>
          <p>
            Assessment: {row.assessmentState}.{" "}
            {row.forecastAt
              ? `Proposed forecast: ${scheduleTime(row.forecastAt, workspace.project.timezone)}`
              : "No current assessed forecast."}
          </p>
          <p>{row.followUp}</p>
          {row.impact && (
            <Impact
              value={row.impact}
              timezone={workspace.project.timezone}
              titles={Object.fromEntries(
                work.tasks.map((t) => [t.id, t.title]),
              )}
            />
          )}
          {row.status === "PENDING" && workspace.canAssess && (
            <>
              <ExtensionEditor
                action="assess"
                {...shared}
                extensionId={row.id}
                version={row.version}
              />
              {row.assessmentId && (
                <ExtensionEditor
                  action="decide"
                  {...shared}
                  extensionId={row.id}
                  assessmentId={row.assessmentId}
                  version={row.version}
                  own={row.own}
                  owner={workspace.isOwner}
                  escalationId={row.escalationId}
                  escalationVersion={row.escalationVersion}
                />
              )}
            </>
          )}
          {row.decisionOutcome && (
            <section>
              <h4>Recorded decision</h4>
              <p>
                {row.decisionOutcome.replaceAll("_", " ")} · {row.decisionActor}
              </p>
              <p>{row.decisionReason}</p>
              {row.decidedAt && (
                <p>{scheduleTime(row.decidedAt, workspace.project.timezone)}</p>
              )}
              {row.selfApproval && <p>Explicit self-approval</p>}
              {row.fallbackId && (
                <p>
                  Authorized extension-scoped absence fallback was used and
                  retained.
                </p>
              )}
            </section>
          )}
        </article>
      ))}
      <p>
        Each page includes up to 25 accessible tasks and 25 extension requests.
      </p>
      <nav aria-label="Extension pages">
        {current > 0 && (
          <Link href={`?page=${current - 1}`}>Previous page</Link>
        )}
        {(workspace.hasMore || work.hasMore) && (
          <Link href={`?page=${current + 1}`}>Next page</Link>
        )}
      </nav>
    </>
  );
}
