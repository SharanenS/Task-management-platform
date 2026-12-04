import { ReportingWorkspace, type ReportParams } from "@/reporting/workspace";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<ReportParams>;
}) {
  return (
    <ReportingWorkspace
      role="MANAGER"
      root="/manager/reports"
      params={await searchParams}
    />
  );
}
