import { EmployeeInteractions } from "@/portals/employee/interactions";

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ page?: string; task?: string }>;
}) {
  return (
    <EmployeeInteractions
      id={(await params).id}
      mode="notifications"
      params={await searchParams}
    />
  );
}
