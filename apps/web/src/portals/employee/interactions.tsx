import Link from "next/link";
import { CoordinationResponse } from "@/project-workspace/coordination-response";
import { notFound, unstable_rethrow } from "next/navigation";
import { requireEmployee } from "./server";
import {
  administrationRequest,
  ProjectChangeRejected,
} from "@/shared/api/account-administration";
import {
  ProjectNotificationsDocument,
  MyCoordinationDocument,
  ProjectExtensionsDocument,
  EmployeePersonalTaskDocument,
} from "@/shared/api/generated";
import { ExtensionEditor } from "@/project-workspace/extension-editor";
import { CoordinationResponseForm } from "./response-form";
import { scheduleTime } from "@/project-workspace/schedule-time";

export async function EmployeeInteractions({
  id,
  mode,
  params,
}: {
  id: string;
  mode: "extensions" | "coordination" | "notifications";
  params: { page?: string; task?: string };
}) {
  const { session } = await requireEmployee();
  const page =
    /^\d{1,5}$/.test(params.page ?? "0") && Number(params.page ?? 0) <= 10000
      ? Number(params.page ?? 0)
      : 0;
  if (mode === "notifications") {
    let data;
    try {
      data = (
        await administrationRequest(session, ProjectNotificationsDocument, {
          id,
          page,
        })
      ).projectNotifications;
    } catch (error) {
      return unavailable(error, id);
    }
    return (
      <>
        <Link href={`/employee/projects/${id}`}>Back to my project work</Link>
        <h1>Project notifications</h1>
        <p>
          Current authorized request and decision activity. This feed does not
          send email or claim read receipts.
        </p>
        {!data.items.length && <p>No accessible notifications on this page.</p>}
        <ul className="employee-cards">
          {data.items.map((n) => (
            <li className="employee-card" key={n.id}>
              <Link
                href={
                  n.destination === "team-extensions"
                    ? `/projects/${id}/extensions`
                    : `/employee/projects/${id}/${n.destination}`
                }
              >
                {n.message}
              </Link>
              <p>{n.createdAt}</p>
            </li>
          ))}
        </ul>
        <Pages page={page} more={data.hasMore} />
      </>
    );
  }
  if (mode === "coordination") {
    let data;
    try {
      data = (
        await administrationRequest(session, MyCoordinationDocument, {
          id,
          page,
        })
      ).myCoordination;
    } catch (error) {
      return unavailable(error, id);
    }
    return (
      <>
        <Link href={`/employee/projects/${id}`}>Back to my project work</Link>
        <h1>Requests and meetings</h1>
        <p>
          Requests addressed to you. Submitting confirms your acknowledgement
          where requested. Alternative times are proposals; the original
          required time is preserved.
        </p>
        {!data.records.length && (
          <p>No requests addressed to you on this page.</p>
        )}
        {data.records.map((r) => (
          <section className="employee-panel" key={r.id} aria-label={r.topic}>
            <h2>{r.topic}</h2>
            <p>{r.details}</p>
            <p>
              {r.kind.replaceAll("_", " ")} | {r.dueAt}
            </p>
            {r.location && <p>Location: {r.location}</p>}
            {r.overdue && <p>Original required time has passed.</p>}
            {r.recipients.map((recipient) => (
              <div key={recipient.accountId}>
                <p>
                  Acknowledgement: {recipient.acknowledgement} | Response:{" "}
                  {recipient.responseState}
                </p>
                {recipient.response ? (
                  <>
                    <h3>Your recorded response</h3>
                    <CoordinationResponse value={recipient.response} />
                    <p>Recorded {recipient.respondedAt}</p>
                  </>
                ) : (
                  <>
                    {r.acknowledgementRequired &&
                      recipient.acknowledgement === "PENDING" && (
                        <CoordinationResponseForm
                          projectId={id}
                          record={r}
                          acknowledgeOnly
                        />
                      )}
                    <CoordinationResponseForm projectId={id} record={r} />
                  </>
                )}
              </div>
            ))}
            {r.followUps.length > 0 && (
              <>
                <h3>Follow-ups</h3>
                <ol>
                  {r.followUps.map((f) => (
                    <li key={f.id}>
                      {f.note} | {f.nextFollowUpAt}
                    </li>
                  ))}
                </ol>
              </>
            )}
          </section>
        ))}
        <Pages page={page} more={data.hasMore} />
      </>
    );
  }
  let data, detail;
  try {
    data = (
      await administrationRequest(session, ProjectExtensionsDocument, {
        id,
        page,
      })
    ).projectExtensions;
    detail = params.task
      ? (
          await administrationRequest(session, EmployeePersonalTaskDocument, {
            projectId: id,
            taskId: params.task,
          })
        ).personalTask
      : null;
  } catch (error) {
    return unavailable(error, id);
  }
  return (
    <>
      <Link href={`/employee/projects/${id}`}>Back to my project work</Link>
      <h1>My extension requests</h1>
      <p>
        Requesting additional working days does not change approved dates or
        stop progress. The request stays pending until assessment and decision
        finish. Original overdue dates remain in task history.
      </p>
      {detail && (
        <section className="employee-panel">
          <h2>{detail.task.title}</h2>
          {["PENDING", "IN_PROGRESS"].includes(detail.task.status) &&
          detail.task.duration !== null ? (
            <ExtensionEditor
              action="request"
              projectId={id}
              projectVersion={detail.project.version}
              taskId={detail.task.id}
              version={detail.version}
            />
          ) : (
            <p>This task is not eligible for an extension request.</p>
          )}
        </section>
      )}
      {!params.task && (
        <p>Open one of your task details to request additional working days.</p>
      )}
      {!data.requests.length && (
        <p>No accessible extension requests on this page.</p>
      )}
      {data.requests
        .filter((r) => r.own)
        .map((r) => (
          <section className="employee-panel" key={r.id}>
            <h2>{r.title}</h2>
            <p>
              {r.status.replaceAll("_", " ")} | {r.days} additional working days
            </p>
            <p>{r.reason}</p>
            <p>Requested {scheduleTime(r.createdAt, data.project.timezone)}</p>
            <p>{r.followUp}</p>
            {r.decisionOutcome && (
              <>
                <h3>Recorded decision</h3>
                <p>
                  {r.decisionOutcome.replaceAll("_", " ")} | {r.decisionActor}
                </p>
                <p>{r.decisionReason}</p>
                <p>{scheduleTime(r.decidedAt, data.project.timezone)}</p>
              </>
            )}
          </section>
        ))}
      <Pages page={page} more={data.hasMore} />
    </>
  );
}
function unavailable(error: unknown, id: string) {
  unstable_rethrow(error);
  if (
    error instanceof ProjectChangeRejected &&
    ["project_not_found", "personal_task_not_found"].includes(error.reason)
  )
    notFound();
  return (
    <section className="employee-panel">
      <h1>Requests unavailable</h1>
      <p role="alert">Your requests could not be loaded. Please try again.</p>
      <Link href={`/employee/projects/${id}`}>Back to my project work</Link>
    </section>
  );
}
function Pages({ page, more }: { page: number; more: boolean }) {
  return (
    <nav aria-label="Request pages">
      {page > 0 && <Link href={`?page=${page - 1}`}>Previous requests</Link>}
      <span>Page {page + 1}</span>
      {more && <Link href={`?page=${page + 1}`}>More requests</Link>}
    </nav>
  );
}
