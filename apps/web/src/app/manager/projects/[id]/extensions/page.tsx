import { ProjectExtensions } from "@/project-workspace/extensions";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ page?: string }>;
}) {
  return (
    <ProjectExtensions
      id={(await params).id}
      page={(await searchParams).page}
    />
  );
}
