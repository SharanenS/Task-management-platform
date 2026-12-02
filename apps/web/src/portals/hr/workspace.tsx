import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { requireHr } from "./server";
import { HrEditor } from "./editor";
import {
  administrationRequest,
  HrChangeRejected,
} from "@/shared/api/account-administration";
import { AccountDenied } from "@/shared/api/account-entry";
import {
  HrEmploymentWorkspaceDocument,
  HrEmploymentProfileDocument,
  type HrEmployeeFieldsFragment,
} from "@/shared/api/generated";
export type HrParams = {
  page?: string;
  search?: string;
  choicePage?: string;
  choiceSearch?: string;
  unitPage?: string;
};
const pageNumber = (s?: string) =>
  /^\d{1,5}$/.test(s ?? "0") && Number(s ?? 0) <= 10000 ? Number(s ?? 0) : 0;
export async function HrWorkspace({
  mode,
  params = {},
  employeeId,
}: {
  mode: "directory" | "organization" | "profile";
  params?: HrParams;
  employeeId?: string;
}) {
  const { session, actor } = await requireHr();
  const page = pageNumber(params.page),
    choicePage = pageNumber(params.choicePage),
    unitPage = pageNumber(params.unitPage);
  const search = (params.search ?? "").slice(0, 100),
    choiceSearch = (params.choiceSearch ?? "").slice(0, 100);
  let data, person;
  try {
    data = (
      await administrationRequest(session, HrEmploymentWorkspaceDocument, {
        page,
        search,
        choicePage,
        choiceSearch,
        unitPage,
      })
    ).hrWorkspace;
    person =
      mode === "profile"
        ? (
            await administrationRequest(session, HrEmploymentProfileDocument, {
              id: employeeId ?? actor.employeeId,
            })
          ).hrEmployee
        : null;
  } catch (error) {
    if (error instanceof AccountDenied) redirect("/access-denied");
    if (
      error instanceof HrChangeRejected &&
      error.reason === "employee_not_found"
    )
      notFound();
    return (
      <section className="hr-panel">
        <h1>Employment records unavailable</h1>
        <p role="alert">
          Your employment records could not be loaded. Please try again.
        </p>
        <Link href="/hr">Back to people workspace</Link>
      </section>
    );
  }
  const options = {
    departments: data.departments,
    jobTitles: data.jobTitles,
    managerOptions: data.managerOptions,
  };
  const emptyOptions = { departments: [], jobTitles: [], managerOptions: [] };
  const href = (change: Partial<HrParams>) =>
    "?" +
    new URLSearchParams({
      page: String(page),
      search,
      choicePage: String(choicePage),
      choiceSearch,
      unitPage: String(unitPage),
      ...change,
    }).toString();
  const choices = (
    <section className="hr-panel">
      <h2>Reporting-manager choices</h2>
      <p>
        Search active employee records for the reporting relationship. A
        reporting title or relationship grants no application permissions.
      </p>
      <form method="get" className="hr-search">
        <input type="hidden" name="page" value={page} />
        <input type="hidden" name="unitPage" value={unitPage} />
        <div>
          <label htmlFor="manager-search">Search reporting managers</label>
          <input
            id="manager-search"
            name="choiceSearch"
            maxLength={100}
            defaultValue={choiceSearch}
          />
        </div>
        <button>Find reporting managers</button>
      </form>
      <Pages
        page={choicePage}
        more={data.hasMoreChoices}
        label="Reporting-manager choice pages"
        href={(p) => href({ choicePage: String(p) })}
      />
    </section>
  );
  return (
    <>
      <p className="hr-kicker">PEOPLE &amp; ORGANIZATION</p>
      <h1>
        {mode === "directory"
          ? "Employee directory"
          : mode === "organization"
            ? "Company structure"
            : person!.displayName}
      </h1>
      {mode === "profile" && (
        <Link href="/hr/employees">Back to employee directory</Link>
      )}
      <p>
        Basic employment details only. Employment records do not grant login,
        account privileges or project access.
      </p>
      {mode === "organization" ? (
        <>
          <div className="hr-grid">
            {(["DEPARTMENT", "JOB_TITLE"] as const).map((kind) => (
              <section
                className="hr-panel"
                key={kind}
                aria-label={
                  kind === "DEPARTMENT" ? "Departments" : "Job titles"
                }
              >
                <h2>{kind === "DEPARTMENT" ? "Departments" : "Job titles"}</h2>
                <HrEditor kind={kind} data={emptyOptions} />
                {(kind === "DEPARTMENT"
                  ? data.departments
                  : data.jobTitles
                ).map((u) => (
                  <section className="hr-panel" aria-label={u.name} key={u.id}>
                    <h3>{u.name}</h3>
                    <p>{u.active ? "Active" : "Archived"}</p>
                    <HrEditor
                      key={u.version}
                      unit={u}
                      kind={kind}
                      data={emptyOptions}
                    />
                  </section>
                ))}
              </section>
            ))}
          </div>
          <Pages
            page={unitPage}
            more={data.hasMoreUnits}
            label="Company structure pages"
            href={(p) => href({ unitPage: String(p) })}
          />
        </>
      ) : (
        <>
          {choices}
          <Pages
            page={unitPage}
            more={data.hasMoreUnits}
            label="Department and title choice pages"
            href={(p) => href({ unitPage: String(p) })}
          />
          {person ? (
            <section className="hr-panel">
              <h2>Employment profile</h2>
              <Facts person={person} />
              <HrEditor key={person.version} person={person} data={options} />
            </section>
          ) : (
            <>
              <section className="hr-panel">
                <h2>Find an employee</h2>
                <form method="get" className="hr-search">
                  <div>
                    <label htmlFor="employee-search">
                      Search employee names
                    </label>
                    <input
                      id="employee-search"
                      name="search"
                      maxLength={100}
                      defaultValue={search}
                    />
                  </div>
                  <button>Search employees</button>
                  <Link href="/hr/employees">Clear</Link>
                </form>
                {!data.employees.length ? (
                  <p>No matching employee records on this page.</p>
                ) : (
                  <ul className="hr-directory">
                    {data.employees.map((e) => (
                      <li key={e.id}>
                        <h3>
                          <Link href={`/hr/employees/${e.id}`}>
                            {e.displayName}
                          </Link>
                        </h3>
                        <Facts person={e} />
                      </li>
                    ))}
                  </ul>
                )}
                <Pages
                  page={page}
                  more={data.hasMore}
                  label="Employee directory pages"
                  href={(p) => href({ page: String(p) })}
                />
              </section>
              <section className="hr-panel">
                <h2>Add an employee record</h2>
                <p>
                  This creates an employment record only. Your administrator
                  handles any later account association.
                </p>
                <HrEditor data={options} />
              </section>
            </>
          )}
        </>
      )}
      <section className="hr-panel">
        <h2>Recent employment changes</h2>
        {!data.history.length ? (
          <p>No basic employment changes recorded.</p>
        ) : (
          <ol>
            {data.history.map((h) => (
              <li key={h.id}>
                <p>
                  {h.entityName} - {h.action.replaceAll("_", " ")}
                </p>
                <p>
                  Recorded by {h.actorName} at {h.createdAt}
                </p>
              </li>
            ))}
          </ol>
        )}
        {data.hasMoreHistory && (
          <p>
            Showing the latest 25 basic employment changes. Older history is
            retained.
          </p>
        )}
      </section>
    </>
  );
}
function Facts({ person }: { person: HrEmployeeFieldsFragment }) {
  return (
    <dl className="hr-facts">
      {[
        ["Department", person.departmentName],
        ["Job title", person.jobTitleName],
        ["Reports to", person.managerName],
        ["Directory record", person.active ? "Active" : "Inactive"],
      ].map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value ?? "Not assigned"}</dd>
        </div>
      ))}
    </dl>
  );
}
function Pages({
  page,
  more,
  href,
  label,
}: {
  page: number;
  more: boolean;
  href: (p: number) => string;
  label: string;
}) {
  return (
    <nav className="hr-pages" aria-label={label}>
      {page > 0 && <Link href={href(page - 1)}>Previous page</Link>}
      <span>Page {page + 1}</span>
      {more && <Link href={href(page + 1)}>Next page</Link>}
    </nav>
  );
}
