import type { ReactNode } from "react";
import { requireHr } from "@/portals/hr/server";
import { HrShell } from "@/portals/hr/shell";
import "@/portals/hr/hr.css";
export default async function Layout({ children }: { children: ReactNode }) {
  const { actor } = await requireHr();
  return <HrShell name={actor.displayName}>{children}</HrShell>;
}
