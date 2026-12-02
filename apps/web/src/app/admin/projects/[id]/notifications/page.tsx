import { ProjectNotifications } from "@/project-workspace/notifications";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ page?: string }>;
}) {
  return (
    <ProjectNotifications
      id={(await params).id}
      page={(await searchParams).page}
    />
  );
}
