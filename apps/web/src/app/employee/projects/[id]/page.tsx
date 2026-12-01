import { EmployeeProject } from "@/portals/employee/workspace";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ page?: string; colleaguePage?: string }>;
}) {
  return <EmployeeProject id={(await params).id} params={await searchParams} />;
}
