import { ReportingWorkspace, type ReportParams } from "@/reporting/workspace";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<ReportParams>;
}) {
  return (
    <ReportingWorkspace
      role="ADMIN"
      root="/admin/reports"
      params={await searchParams}
    />
  );
}
