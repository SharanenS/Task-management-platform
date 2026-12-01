import "server-only";
import { redirect } from "next/navigation";
import { requireProjectViewer } from "@/project-workspace/server";

export async function requireEmployee() {
  const current = await requireProjectViewer();
  if (current.actor.companyRoles[0] !== "EMPLOYEE") redirect("/access-denied");
  return current;
}
