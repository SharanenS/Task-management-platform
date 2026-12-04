import Link from "next/link";
import { redirect } from "next/navigation";
import { currentSession, sessionCookie } from "@/shared/auth/session";
import { accountEntry, AccountDenied } from "@/shared/api/account-entry";
import { administrationRequest } from "@/shared/api/account-administration";
import {
  RoleReportDocument,
  MyReportJobsDocument,
} from "@/shared/api/generated";
import { ExportForm } from "./export-form";
import "./reporting.css";

export type ReportParams = { kind?: string; page?: string; queued?: string };

function Chart({
  title,
  points,
}: {
  title: string;
  points: { label: string; value: number }[];
}) {
  const max = Math.max(1, ...points.map((p) => p.value));
  return (
    <section className="report-chart">
      <h2>{title}</h2>
      <svg
        viewBox={`0 0 600 ${Math.max(60, points.length * 38)}`}
        role="img"
        aria-label={`${title}. Exact values follow in the table.`}
      >
        <title>{title}</title>
        <desc>
          Horizontal bars show authorized record counts. Labels and values are
          also available in the table below.
        </desc>
        {points.map((p, i) => (
          <g key={p.label}>
            <text x="8" y={i * 38 + 23}>
              {p.label.slice(0, 28)}
            </text>
            <rect
              x="265"
              y={i * 38 + 6}
              width={(p.value / max) * 270}
              height="23"
              rx="5"
            />
            <text x="550" y={i * 38 + 23}>
              {p.value}
            </text>
          </g>
        ))}
      </svg>
      <table>
        <caption>{title} — exact authorized counts</caption>
        <thead>
          <tr>
            <th scope="col">Category</th>
            <th scope="col">Count</th>
          </tr>
        </thead>
        <tbody>
          {points.map((p) => (
            <tr key={p.label}>
              <th scope="row">{p.label}</th>
              <td>{p.value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export async function ReportingWorkspace({
  role,
  root,
  projectId,
  params = {},
}: {
  role: "ADMIN" | "MANAGER" | "EMPLOYEE" | "HR";
  root: string;
  projectId?: string;
  params?: ReportParams;
}) {
  if (!(await sessionCookie())) redirect("/sign-in");
  let session, actor;
  try {
    session = await currentSession();
  } catch {
    redirect("/session-unavailable");
  }
  if (!session) redirect("/auth/expired");
  try {
    actor = await accountEntry(session);
  } catch (error) {
    if (error instanceof AccountDenied) redirect("/access-denied");
    redirect("/session-unavailable");
  }
  if (actor.companyRoles.length !== 1 || actor.companyRoles[0] !== role)
    redirect("/access-denied");
  const kind =
    role === "HR" || (role === "ADMIN" && params.kind === "EMPLOYMENT")
      ? "EMPLOYMENT"
      : "WORK";
  const page = /^\d{1,4}$/.test(params.page ?? "0")
    ? Number(params.page ?? 0)
    : 0;
  let report, jobs;
  try {
    report = (
      await administrationRequest(session, RoleReportDocument, {
        kind,
        projectId: projectId ?? null,
      })
    ).roleReport;
    jobs = (
      await administrationRequest(session, MyReportJobsDocument, { page })
    ).reportJobs;
  } catch (error) {
    if (error instanceof AccountDenied) redirect("/access-denied");
    return (
      <section className="report-panel">
        <h1>Reports</h1>
        <p role="alert">
          Reports are unavailable. No counts or forecasts have been estimated.
          Check current access and try again.
        </p>
      </section>
    );
  }
  return (
    <div className="report-workspace">
      <p className="report-kicker">CURRENT AUTHORIZED DATA</p>
      <h1>{report.title}</h1>
      <p>{report.note}</p>
      <p>
        Generated at {report.generatedAt}. Scope:{" "}
        {report.scope.replaceAll("_", " ").toLowerCase()}.
      </p>
      {role === "ADMIN" && !projectId && (
        <nav aria-label="Report categories">
          <Link href={`${root}?kind=WORK`}>Work report</Link>
          <Link href={`${root}?kind=EMPLOYMENT`}>Employment report</Link>
        </nav>
      )}
      <div className="report-metrics">
        {report.metrics.map((m) => (
          <section key={m.label}>
            <h2>{m.label}</h2>
            <p>{m.value}</p>
          </section>
        ))}
      </div>
      <div className="report-charts">
        <Chart
          title={
            kind === "WORK"
              ? "Task status distribution"
              : "Active employees by department"
          }
          points={report.distribution}
        />
        {report.trend.length > 0 && (
          <Chart
            title="Completed tasks — last seven UTC days"
            points={report.trend}
          />
        )}
      </div>
      <section className="report-panel">
        <h2>
          {kind === "WORK" ? "Confirmed task timeline" : "Employment records"}
        </h2>
        <p>
          {report.totalRows} authorized rows. Showing the first{" "}
          {report.rows.length}; a queued CSV includes all {report.totalRows}{" "}
          rows from its generation snapshot.
        </p>
        {report.rows.length === 0 ? (
          <p>No authorized records yet.</p>
        ) : (
          <div className="report-table">
            <table>
              <caption>{report.title} — authorized source records</caption>
              <thead>
                <tr>
                  {report.columns.map((c) => (
                    <th scope="col" key={c}>
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {report.rows.map((r) => (
                  <tr key={r.key}>
                    {r.cells.map((cell, i) => (
                      <td key={i}>{cell || "Not recorded"}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="report-panel">
        <h2>Private CSV exports</h2>
        <ExportForm kind={kind} projectId={projectId} root={root} />
        {params.queued && (
          <p role="status">
            Report request recorded. Refresh the list to check its status.
          </p>
        )}
        <form method="get" action={root}>
          <input type="hidden" name="kind" value={kind} />
          <button>Refresh report status</button>
        </form>
        {!jobs.items.length && <p>No report requests yet.</p>}
        <ul className="report-jobs">
          {jobs.items.map((j) => (
            <li key={j.id}>
              <strong>
                {j.kind === "EMPLOYMENT" ? "Employment CSV" : "Work CSV"}
              </strong>
              <p>
                Requested {j.createdAt} · {j.state} · Expires {j.expiresAt}
              </p>
              {j.completedAt && (
                <p>Finished {j.completedAt}. This is a generated snapshot.</p>
              )}
              {j.failureCode && (
                <p>
                  Report unavailable: {j.failureCode.replaceAll("_", " ")}.
                  Refresh to check the outcome.
                </p>
              )}
              {j.state === "SUCCEEDED" && (
                <a href={`/reports/${j.id}/download`}>Download CSV</a>
              )}
            </li>
          ))}
        </ul>
        <nav aria-label="Report request pages">
          {page > 0 && (
            <Link href={`${root}?kind=${kind}&page=${page - 1}`}>
              Previous requests
            </Link>
          )}
          {jobs.hasMore && (
            <Link href={`${root}?kind=${kind}&page=${page + 1}`}>
              More requests
            </Link>
          )}
        </nav>
      </section>
    </div>
  );
}
