import {
  EmploymentWorkspace,
  type EmploymentParams,
} from "@/employment-workspace/workspace";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<EmploymentParams>;
}) {
  return <EmploymentWorkspace admin params={await searchParams} />;
}
