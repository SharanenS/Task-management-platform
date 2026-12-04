import { ProjectHandover } from "@/employment-workspace/handover";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ page?: string }>;
}) {
  const { id } = await params;
  const query = await searchParams;
  const n = Number(query.page ?? 0);
  return (
    <ProjectHandover
      id={id}
      page={Number.isInteger(n) && n >= 0 && n <= 10000 ? n : 0}
    />
  );
}
