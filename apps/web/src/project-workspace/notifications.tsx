import Link from "next/link";
import { requireProjectViewer } from "./server";
import { administrationRequest } from "@/shared/api/account-administration";
import { ProjectNotificationsDocument } from "@/shared/api/generated";

export async function ProjectNotifications({
  id,
  page = "0",
}: {
  id: string;
  page?: string;
}) {
  const { session, root } = await requireProjectViewer();
  const current =
    /^\d{1,5}$/.test(page) && Number(page) <= 10000 ? Number(page) : 0;
  let data;
  try {
    data = (
      await administrationRequest(session, ProjectNotificationsDocument, {
        id,
        page: current,
      })
    ).projectNotifications;
  } catch {
    return (
      <>
        <h1>Project notifications</h1>
        <p role="alert">
          Notifications are unavailable. Check current project access and try
          again.
        </p>
      </>
    );
  }
  return (
    <>
      <Link href={`${root}/${id}`}>Back to project</Link>
      <h1>Project notifications</h1>
      <p>
        Current authorized request and decision activity. No email or read
        receipts are implied.
      </p>
      {!data.items.length && <p>No accessible notifications on this page.</p>}
      <ul>
        {data.items.map((n) => (
          <li key={n.id}>
            <Link href={`${root}/${id}/${n.destination}`}>{n.message}</Link>
            <p>{n.createdAt}</p>
          </li>
        ))}
      </ul>
      <nav aria-label="Notification pages">
        {current > 0 && (
          <Link href={`?page=${current - 1}`}>Previous requests</Link>
        )}
        {data.hasMore && (
          <Link href={`?page=${current + 1}`}>More requests</Link>
        )}
      </nav>
    </>
  );
}
