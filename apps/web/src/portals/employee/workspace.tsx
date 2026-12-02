import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { requireEmployee } from "./server";
import {
  administrationRequest,
  ProjectChangeRejected,
} from "@/shared/api/account-administration";
import { AccountDenied } from "@/shared/api/account-entry";
import {
  EmployeeAssignedProjectsDocument,
  EmployeePersonalWorkDocument,
  EmployeePersonalTaskDocument,
  type PersonalTaskFieldsFragment,
} from "@/shared/api/generated";
import { scheduleTime } from "@/project-workspace/schedule-time";
import { EmployeeExecutionForm } from "./execution-form";

const pageNumber = (value?: string) =>
  value && /^\d{1,5}$/.test(value) && Number(value) <= 10000
    ? Number(value)
    : 0;
const labels: Record<string, string> = {
  READY: "Ready to start",
  WAITING_FOR_DATE: "Scheduled for later",
  WAITING_FOR_PREREQUISITES: "Waiting for prerequisites",
  UNASSESSED: "Readiness needs assessment",
  NOT_READY: "Not ready",
  IN_PROGRESS: "In progress",
  AWAITING_REVIEW: "Awaiting review",
  COMPLETED: "Completed",
  PENDING: "Pending",
  CANCELLED: "Cancelled",
};
function unavailable(error: unknown) {
  if (error instanceof AccountDenied) redirect("/access-denied");
  if (
    error instanceof ProjectChangeRejected &&
    [
      "project_not_found",
      "personal_task_not_found",
      "invalid_identifier",
    ].includes(error.reason)
  )
    notFound();
  return (
    <section className="employee-panel">
      <h1>Work unavailable</h1>
      <p role="alert">Your work could not be loaded. Please try again later.</p>
      <Link href="/employee/projects">Back to assigned projects</Link>
    </section>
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
  href: (page: number) => string;
  label: string;
}) {
  return (
    <nav className="employee-pages" aria-label={label}>
      {page > 0 && <Link href={href(page - 1)}>Previous</Link>}
      <span>Page {page + 1}</span>
      {more && <Link href={href(page + 1)}>Next</Link>}
    </nav>
  );
}
export async function EmployeeProjects({
  overview = false,
  params = {},
}: {
  overview?: boolean;
  params?: { page?: string; search?: string };
}) {
  const { session } = await requireEmployee();
  const page = pageNumber(params.page);
  const search =
    typeof params.search === "string" ? params.search.slice(0, 100) : "";
  let data;
  try {
    data = (
      await administrationRequest(session, EmployeeAssignedProjectsDocument, {
        page,
        search,
      })
    ).employeeProjects;
  } catch (error) {
    return unavailable(error);
  }
  return (
    <>
      <p className="employee-kicker">YOUR PERSONAL WORKSPACE</p>
      <h1>{overview ? "My workspace" : "Assigned projects"}</h1>
      <p className="employee-intro">
        Open an assigned project to review your tasks, working-day schedule and
        readiness. Project leadership applies only where you have a current
        appointment.
      </p>
      {overview && (
        <div className="employee-links">
          <Link href="/employee/projects">View assigned projects</Link>
        </div>
      )}
      <form
        method="get"
        action="/employee/projects"
        className="employee-search"
      >
        <label>
          Search assigned projects
          <input name="search" defaultValue={search} maxLength={100} />
        </label>
        <button>Search</button>
        <Link href="/employee/projects">Clear</Link>
      </form>
      {!data.projects.length ? (
        <section className="employee-panel">
          <h2>
            {search
              ? "No matching assigned projects"
              : "No active project appointments"}
          </h2>
          <p>
            {search
              ? "Try another project name or clear the search."
              : "Your project owner will appoint you when your work is ready. No project access is granted by your employee role alone."}
          </p>
        </section>
      ) : (
        <ul className="employee-cards">
          {data.projects.map((p) => (
            <li className="employee-card" key={p.id}>
              <h2>
                <Link href={`/employee/projects/${p.id}`}>{p.name}</Link>
              </h2>
              <p>Project owner: {p.ownerName}</p>
              <p>{p.objectives}</p>
              <Link href={`/employee/projects/${p.id}`}>
                Open my project work
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Pages
        page={page}
        more={data.hasMore}
        label="Assigned project pages"
        href={(p) =>
          `/employee/projects?page=${p}&search=${encodeURIComponent(search)}`
        }
      />
    </>
  );
}
export async function EmployeeProject({
  id,
  params = {},
}: {
  id: string;
  params?: { page?: string; colleaguePage?: string };
}) {
  const { session } = await requireEmployee();
  const page = pageNumber(params.page),
    colleaguePage = pageNumber(params.colleaguePage);
  let data;
  try {
    data = (
      await administrationRequest(session, EmployeePersonalWorkDocument, {
        id,
        page,
        colleaguePage,
      })
    ).personalWork;
  } catch (error) {
    return unavailable(error);
  }
  return (
    <>
      <Link href="/employee/projects">Back to assigned projects</Link>
      <p className="employee-kicker">ASSIGNED PROJECT</p>
      <h1>{data.project.name}</h1>
      <p className="employee-intro">{data.project.objectives}</p>
      <p>
        Project owner: {data.project.ownerName} · Schedule timezone:{" "}
        {data.project.timezone}
      </p>
      <div className="employee-links">
        <Link href={`/projects/${id}/members`}>Project membership</Link>
        <Link href={`/employee/projects/${id}/notifications`}>
          Project notifications
        </Link>
        <Link href={`/employee/projects/${id}/coordination`}>
          Requests and meetings
        </Link>
        <Link href={`/employee/projects/${id}/extensions`}>
          My extension requests
        </Link>
        {data.isLeader && (
          <Link href={`/projects/${id}/tasks`}>Open team-leader planning</Link>
        )}
      </div>
      <section aria-labelledby="personal-tasks">
        <h2 id="personal-tasks">My tasks</h2>
        {!data.tasks.length ? (
          <p className="employee-panel">
            No tasks are currently assigned to you on this page.
          </p>
        ) : (
          <ul className="employee-cards">
            {data.tasks.map((task) => (
              <li className="employee-card" key={task.id}>
                <h2>
                  <Link href={`/employee/projects/${id}/tasks/${task.id}`}>
                    {task.title}
                  </Link>
                </h2>
                <p>
                  <span className="employee-status">
                    {labels[task.status] ?? task.status}
                  </span>
                </p>
                <p>
                  {labels[task.readiness] ??
                    task.readiness.replaceAll("_", " ").toLowerCase()}
                </p>
                <p>
                  Planned finish:{" "}
                  {scheduleTime(task.dueAt, data.project.timezone)}
                </p>
                <Link href={`/employee/projects/${id}/tasks/${task.id}`}>
                  View my task details
                </Link>
              </li>
            ))}
          </ul>
        )}
        <Pages
          page={page}
          more={data.hasMore}
          label="My task pages"
          href={(p) =>
            `/employee/projects/${id}?page=${p}&colleaguePage=${colleaguePage}`
          }
        />
      </section>
      <section className="employee-panel" aria-labelledby="colleague-tasks">
        <h2 id="colleague-tasks">Colleague task summaries</h2>
        <p>
          Task titles, assignees and general statuses are shared within this
          project. Detailed work and schedules remain private.
        </p>
        {!data.colleagues.length ? (
          <p>No colleague tasks on this page.</p>
        ) : (
          <ul className="employee-peer-list">
            {data.colleagues.map((t) => (
              <li key={t.id}>
                <div>
                  <strong>{t.title}</strong>
                  <p>{t.assigneeName ?? "Unassigned"}</p>
                </div>
                <span>{labels[t.status] ?? t.status}</span>
              </li>
            ))}
          </ul>
        )}
        <Pages
          page={colleaguePage}
          more={data.hasMoreColleagues}
          label="Colleague task pages"
          href={(p) =>
            `/employee/projects/${id}?page=${page}&colleaguePage=${p}`
          }
        />
      </section>
    </>
  );
}
function TaskFacts({
  task,
  timezone,
}: {
  task: PersonalTaskFieldsFragment;
  timezone: string;
}) {
  const facts = [
    ["Status", labels[task.status] ?? task.status],
    [
      "Readiness",
      labels[task.readiness] ??
        task.readiness.replaceAll("_", " ").toLowerCase(),
    ],
    ["Assigned", scheduleTime(task.assignedAt, timezone)],
    ["Requested start", task.requestedStart ?? "Not planned"],
    ["Planned start", scheduleTime(task.startsAt, timezone)],
    ["Planned finish", scheduleTime(task.dueAt, timezone)],
    [
      "Working days",
      task.duration === null ? "Not planned" : String(task.duration),
    ],
    ["Original planned start", scheduleTime(task.originalStartsAt, timezone)],
    ["Original planned finish", scheduleTime(task.originalDueAt, timezone)],
    [
      "Recorded progress",
      task.progress === null ? "Not started" : `${task.progress}%`,
    ],
    ["Actual start", scheduleTime(task.startedAt, timezone)],
    ["Approved completion", scheduleTime(task.completedAt, timezone)],
  ];
  return (
    <dl className="employee-facts">
      {facts.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
export async function EmployeeTaskDetail({
  id,
  taskId,
}: {
  id: string;
  taskId: string;
}) {
  const { session } = await requireEmployee();
  let data;
  try {
    data = (
      await administrationRequest(session, EmployeePersonalTaskDocument, {
        projectId: id,
        taskId,
      })
    ).personalTask;
  } catch (error) {
    return unavailable(error);
  }
  const task = data.task;
  const execution = {
    project: { id: data.project.id, version: data.project.version },
    version: data.version,
    task: { id: task.id, progress: task.progress, blocker: task.blocker },
  };
  return (
    <>
      <Link href={`/employee/projects/${id}`}>Back to my project work</Link>
      <p className="employee-kicker">MY TASK · {data.project.name}</p>
      <h1>{task.title}</h1>
      <Link href={`/employee/projects/${id}/extensions?task=${taskId}`}>
        Request additional working days and track decisions
      </Link>
      <p className="employee-intro">
        Private details for your current assignment. Schedule times use{" "}
        {data.project.timezone}. Readiness describes current prerequisites; it
        does not guarantee capacity or completion.
      </p>
      <section className="employee-panel">
        <h2>Task details</h2>
        <h3>Instructions</h3>
        <p className="employee-copy">{task.instructions}</p>
        <h3>Acceptance criteria</h3>
        <p className="employee-copy">{task.acceptanceCriteria}</p>
        <TaskFacts task={task} timezone={data.project.timezone} />
        {task.issue && (
          <p role="status">
            Schedule needs attention:{" "}
            {task.issue.replaceAll("_", " ").toLowerCase()}. Ask your project
            leader to review it.
          </p>
        )}
        {task.blocker && (
          <>
            <h3>Your recorded blocker</h3>
            <p className="employee-copy">{task.blocker}</p>
          </>
        )}
      </section>
      <section className="employee-panel" aria-labelledby="task-execution">
        <h2 id="task-execution">My work updates</h2>
        {task.status === "PENDING" &&
          (data.canAct ? (
            <EmployeeExecutionForm
              key={`start-${data.version}`}
              detail={execution}
              action="START"
            />
          ) : (
            <p>
              A known schedule, reached start date and completed prerequisites
              are required before you can start.
            </p>
          ))}
        {task.status === "IN_PROGRESS" && data.canAct && (
          <>
            <EmployeeExecutionForm
              key={`progress-${data.version}`}
              detail={execution}
              action="PROGRESS"
            />
            <EmployeeExecutionForm
              key={`submit-${data.version}`}
              detail={execution}
              action="SUBMIT"
            />
          </>
        )}
        {task.status === "AWAITING_REVIEW" && (
          <p role="status">
            Your completion submission is awaiting review. Work remains
            unapproved until a review decision is recorded.
          </p>
        )}
        {task.status === "COMPLETED" && (
          <p role="status">
            Completion has been approved. Your recorded progress and planned
            dates remain separate from that decision.
          </p>
        )}
        <h3>Your recent updates</h3>
        {!data.workHistory.length ? (
          <p>No work updates recorded yet.</p>
        ) : (
          <ol className="employee-history">
            {data.workHistory.map((update) => (
              <li key={update.id}>
                <strong>
                  {labels[update.status] ?? update.status} · {update.progress}%
                </strong>
                <p>{scheduleTime(update.createdAt, data.project.timezone)}</p>
                <p className="employee-copy">{update.note}</p>
                {update.blocker && (
                  <p className="employee-copy">Blocker: {update.blocker}</p>
                )}
              </li>
            ))}
          </ol>
        )}
        {data.hasMoreHistory && (
          <p>
            Showing the latest 25 updates. Earlier updates remain in the project
            history.
          </p>
        )}
      </section>
      <section className="employee-panel" aria-labelledby="my-submissions">
        <h2 id="my-submissions">My submissions and feedback</h2>
        {!data.submissions.length ? (
          <p>No completion submissions yet.</p>
        ) : (
          <ol className="employee-history">
            {data.submissions.map((submission) => (
              <li key={submission.id}>
                <strong>
                  {submission.pending
                    ? "Awaiting review"
                    : submission.decision?.outcome === "RETURN"
                      ? "Returned for changes"
                      : "Completion approved"}
                </strong>
                <p>
                  Submitted:{" "}
                  {scheduleTime(submission.submittedAt, data.project.timezone)}
                </p>
                <p className="employee-copy">{submission.summary}</p>
                {submission.decision && (
                  <>
                    <p>
                      Reviewed by {submission.decision.actorName} ·{" "}
                      {scheduleTime(
                        submission.decision.decidedAt,
                        data.project.timezone,
                      )}
                    </p>
                    <p className="employee-copy">
                      {submission.decision.feedback}
                    </p>
                    {submission.decision.selfApproval && (
                      <p>
                        Explicit contextual leader self-approval was recorded.
                      </p>
                    )}
                  </>
                )}
              </li>
            ))}
          </ol>
        )}
        {data.hasMoreSubmissions && (
          <p>
            Showing the latest 25 submissions for this assignment. Earlier
            submissions remain retained.
          </p>
        )}
      </section>
      <section className="employee-panel">
        <h2>Prerequisites</h2>
        {!task.prerequisites.length ? (
          <p>No prerequisite tasks.</p>
        ) : (
          <ul className="employee-peer-list">
            {task.prerequisites.map((t) => (
              <li key={t.id}>
                <div>
                  <strong>{t.title}</strong>
                  <p>{t.assigneeName ?? "Unassigned"}</p>
                </div>
                <span>{labels[t.status] ?? t.status}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
