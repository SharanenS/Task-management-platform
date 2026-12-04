import { ReportingWorkspace, type ReportParams } from "@/reporting/workspace";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<ReportParams>;
}) {
  const { id } = await params;
  return (
    <ReportingWorkspace
      role="ADMIN"
      root={`/admin/projects/${id}/reports`}
      projectId={id}
      params={await searchParams}
    />
  );
}
