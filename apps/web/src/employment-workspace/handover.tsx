import Link from "next/link";
import { redirect, notFound } from "next/navigation";
import { requireProjectAuthor } from "@/portals/manager/server";
import { AccountDenied } from "@/shared/api/account-entry";
import {
  administrationRequest,
  LifecycleChangeRejected,
  ProjectChangeRejected,
} from "@/shared/api/account-administration";
import {
  OwnershipCandidatesDocument,
  OwnershipHistoryDocument,
  ProjectDetailDocument,
} from "@/shared/api/generated";
import { OwnershipForm } from "./forms";
import "./employment.css";
export async function ProjectHandover({
  id,
  page = 0,
}: {
  id: string;
  page?: number;
}) {
  const { session, root } = await requireProjectAuthor();
  let project, candidates, history;
  try {
    project = (
      await administrationRequest(session, ProjectDetailDocument, { id })
    ).project;
    candidates = (
      await administrationRequest(session, OwnershipCandidatesDocument, {
        page,
      })
    ).ownershipCandidates;
    history = (
      await administrationRequest(session, OwnershipHistoryDocument, {
        projectId: id,
      })
    ).ownershipHistory;
  } catch (error) {
    if (error instanceof AccountDenied) redirect("/access-denied");
    if (
      error instanceof LifecycleChangeRejected ||
      error instanceof ProjectChangeRejected
    )
      notFound();
    return (
      <>
        <h1>Project handover</h1>
        <p role="alert">
          Handover services are unavailable. No transfer was confirmed.
        </p>
      </>
    );
  }
  return (
    <>
      <h1>Project ownership handover</h1>
      <Link href={`${root}/${id}`}>Back to project</Link>
      <section className="employment-panel">
        <h2>{project.name}</h2>
        <p>
          Current owner: {project.ownerName}. Original creator:{" "}
          {project.creatorName}.
        </p>
        <p className="employment-intro">
          Only the current owner or ADMIN can confirm this transfer to an active
          MANAGER or ADMIN. The original creator, deadlines, assignments and
          review history remain intact. The previous owner loses owner authority
          immediately.
        </p>
        <OwnershipForm
          projectId={id}
          version={project.version}
          root={root}
          candidates={candidates.candidates.filter(
            (c) => c.accountId !== project.ownerId,
          )}
        />
        <nav aria-label="Owner candidates">
          {page > 0 && <Link href={`?page=${page - 1}`}>Previous owners</Link>}
          {candidates.hasMore && (
            <Link href={`?page=${page + 1}`}>Next owners</Link>
          )}
        </nav>
      </section>
      <section className="employment-panel">
        <h2>Ownership history</h2>
        {!history.changes.length && <p>No ownership transfers recorded.</p>}
        <ol className="employment-history">
          {history.changes.map((change) => (
            <li key={change.id}>
              {change.previousOwnerName} to {change.ownerName}
              <p>{change.reason}</p>
              <span>Project version {change.projectVersion}</span>
            </li>
          ))}
        </ol>
        {history.hasMore && (
          <p>Showing the latest 25 transfers; earlier history is retained.</p>
        )}
      </section>
    </>
  );
}
