import Link from "next/link";

import { redirect } from "next/navigation";

import { requireHr } from "@/portals/hr/server";

import { requireAdministrator } from "@/portals/admin/server";

import { AccountDenied } from "@/shared/api/account-entry";

import { administrationRequest } from "@/shared/api/account-administration";

import {
  EmploymentLifecycleDocument,
  EmploymentResponsibilitiesDocument,
  HrEmploymentWorkspaceDocument,
  OrganizationWorkspaceDocument,
} from "@/shared/api/generated";

import { EmploymentForm } from "./forms";

import "./employment.css";

export type EmploymentParams = {
  page?: string;
  employeePage?: string;
  search?: string;
  inspect?: string;
};

const number = (value?: string) =>
  /^\d{1,5}$/.test(value ?? "0") && Number(value ?? 0) <= 10000
    ? Number(value ?? 0)
    : 0;

export async function EmploymentWorkspace({
  admin = false,
  params = {},
}: {
  admin?: boolean;
  params?: EmploymentParams;
}) {
  const { session } = await (admin ? requireAdministrator() : requireHr()),
    root = admin ? "/admin/lifecycle" : "/hr/lifecycle";

  const page = number(params.page),
    employeePage = number(params.employeePage),
    search = (params.search ?? "").slice(0, 100);

  let data, options, counts;

  try {
    data = (
      await administrationRequest(session, EmploymentLifecycleDocument, {
        page,
      })
    ).employmentLifecycle;

    options = admin
      ? (
          await administrationRequest(session, OrganizationWorkspaceDocument, {
            page: employeePage,
            search,
          })
        ).organizationWorkspace
      : (
          await administrationRequest(session, HrEmploymentWorkspaceDocument, {
            page: employeePage,
            search,
            choicePage: employeePage,
            choiceSearch: search,
            unitPage: 0,
          })
        ).hrWorkspace;

    if (params.inspect)
      counts = (
        await administrationRequest(
          session,
          EmploymentResponsibilitiesDocument,
          { employeeId: params.inspect },
        )
      ).employmentResponsibilities;
  } catch (error) {
    if (error instanceof AccountDenied) redirect("/access-denied");
    return (
      <>
        <h1>Employment lifecycle</h1>
        <p role="alert">
          Employment services are unavailable. No completion has been recorded.
          Refresh to check the current outcome.
        </p>
      </>
    );
  }

  const url = (changes: Partial<EmploymentParams>) =>
    `${root}?${new URLSearchParams({ page: String(page), employeePage: String(employeePage), search, ...changes })}`;

  return (
    <>
      <h1>Employment lifecycle</h1>
      <p className="employment-intro">
        Coordinate onboarding, transfers and offboarding. Employment details do
        not grant application permissions. ADMIN retains account authority;
        project owners and ADMIN carry out project handovers.
      </p>

      {admin && (
        <p>
          <Link href="/admin/accounts">Manage application accounts</Link> ·{" "}
          <Link href="/admin/projects">Manage project handovers</Link>
        </p>
      )}

      {counts && (
        <section className="employment-panel">
          <h2>Current handover responsibilities</h2>
          <p className="employment-intro">
            Counts only; private project and task details remain with their
            authorized owners. Completion checks these counts again.
          </p>
          <div className="employment-counts">
            <span>Owned projects: {counts.ownedProjects}</span>
            <span>Active tasks: {counts.activeTasks}</span>
            <span>Project appointments: {counts.activeAppointments}</span>
            <span>Direct reports: {counts.reportingEmployees}</span>
          </div>
        </section>
      )}

      <section className="employment-panel">
        <h2>Open an employment case</h2>
        <form action={root} method="get">
          <label>
            Find employee
            <input name="search" defaultValue={search} maxLength={100} />
          </label>
          <button>Search directory</button>
        </form>
        <p>
          Choose an existing directory record. For onboarding, create the basic
          employee record first.
        </p>
        <Link href={admin ? "/admin/employees" : "/hr/employees"}>
          Employee directory
        </Link>
        <EmploymentForm
          root={root}
          employees={options.employees}
          departments={options.departments}
          jobTitles={options.jobTitles}
        />
        <nav aria-label="Employee choices">
          {employeePage > 0 && (
            <Link href={url({ employeePage: String(employeePage - 1) })}>
              Previous employees
            </Link>
          )}
          {options.hasMore && (
            <Link href={url({ employeePage: String(employeePage + 1) })}>
              Next employees
            </Link>
          )}
        </nav>
      </section>

      <h2>Employment cases and retained history</h2>
      {!data.cases.length && <p>No employment cases yet.</p>}

      {data.cases.map((row) => {
        const actions = [
          "NOTE",
          ...(row.kind !== "TRANSFER" &&
          ["NONE", "DECLINED"].includes(row.accessState)
            ? ["REQUEST_ACCESS"]
            : []),
          ...(admin && row.accessState === "PENDING"
            ? ["RESOLVE_ACCESS", "DECLINE_ACCESS"]
            : []),
          ...(row.kind === "TRANSFER" || row.accessState === "RESOLVED"
            ? ["COMPLETE"]
            : []),
          ...(row.accessState !== "PENDING" ? ["CANCEL"] : []),
        ];

        return (
          <section
            key={row.id}
            className="employment-panel"
            aria-label={`${row.employeeName} ${row.kind.toLowerCase()} case`}
          >
            <h3 className="employment-heading">
              {row.employeeName} · {row.kind.toLowerCase()}
            </h3>
            <p>
              Case: {row.state} · Account request: {row.accessState} · Version{" "}
              {row.version}
            </p>
            <p>{row.reason}</p>
            {row.kind === "OFFBOARDING" && (
              <Link href={url({ inspect: row.employeeId })}>
                Check handover responsibilities
              </Link>
            )}

            {row.state === "OPEN" && (
              <>
                <p className="employment-intro">
                  {row.accessState === "PENDING"
                    ? "The account request awaits ADMIN. Notes can be added while it is pending."
                    : row.kind === "TRANSFER"
                      ? "Completion applies the confirmed destination if the original employment version is still current. It does not change account roles."
                      : "Resolve the account request and all handover requirements before completing."}
                </p>
                <EmploymentForm
                  root={root}
                  command={{
                    caseId: row.id,
                    version: row.version,
                    employeeVersion: row.employeeVersion,
                  }}
                  actions={actions}
                />
              </>
            )}

            <details>
              <summary>Case history</summary>
              <ol className="employment-history">
                {row.history.map((event) => (
                  <li key={event.id}>
                    <strong>{event.action}</strong> · {event.actorName}
                    <p>{event.note}</p>
                    <time dateTime={event.createdAt}>
                      {new Date(event.createdAt).toLocaleString("en-GB", {
                        timeZone: "UTC",
                      })}{" "}
                      UTC
                    </time>
                  </li>
                ))}
              </ol>
              {row.hasMoreHistory && (
                <p>
                  Showing the latest 25 events; earlier history is retained.
                </p>
              )}
            </details>
          </section>
        );
      })}

      <nav aria-label="Employment case pages">
        {page > 0 && (
          <Link href={url({ page: String(page - 1) })}>Previous cases</Link>
        )}
        {data.hasMore && (
          <Link href={url({ page: String(page + 1) })}>Next cases</Link>
        )}
      </nav>
    </>
  );
}
