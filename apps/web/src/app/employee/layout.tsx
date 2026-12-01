import type { ReactNode } from "react";
import { requireEmployee } from "@/portals/employee/server";
import { EmployeeShell } from "@/portals/employee/shell";
import "@/portals/employee/employee.css";
export const dynamic = "force-dynamic";
export default async function Layout({ children }: { children: ReactNode }) {
  const { actor } = await requireEmployee();
  return <EmployeeShell name={actor.displayName}>{children}</EmployeeShell>;
}
