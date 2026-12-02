import { HrWorkspace, type HrParams } from "@/portals/hr/workspace";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<HrParams>;
}) {
  return (
    <HrWorkspace
      mode="profile"
      employeeId={(await params).id}
      params={await searchParams}
    />
  );
}
