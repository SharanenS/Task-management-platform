import { EmployeeTaskDetail } from "@/portals/employee/workspace";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string; taskId: string }>;
}) {
  const { id, taskId } = await params;
  return <EmployeeTaskDetail id={id} taskId={taskId} />;
}
