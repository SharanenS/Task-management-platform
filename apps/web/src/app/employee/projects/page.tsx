import { EmployeeProjects } from "@/portals/employee/workspace";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ page?: string; search?: string }>;
}) {
  return <EmployeeProjects params={await searchParams} />;
}
