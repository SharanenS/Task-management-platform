import { redirect } from "next/navigation";
import { requireProjectViewer } from "@/project-workspace/server";
export default async function Page() {
  const { actor, root } = await requireProjectViewer();
  redirect(actor.companyRoles[0] === "EMPLOYEE" ? "/employee/projects" : root);
}
