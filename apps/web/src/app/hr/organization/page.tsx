import { HrWorkspace, type HrParams } from "@/portals/hr/workspace";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<HrParams>;
}) {
  return <HrWorkspace mode="organization" params={await searchParams} />;
}
