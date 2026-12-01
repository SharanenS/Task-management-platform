import Link from "next/link";
import type { ReactNode } from "react";
import { EmployeeNavigation } from "./navigation";
export function EmployeeShell({
  name,
  children,
}: {
  name: string;
  children: ReactNode;
}) {
  return (
    <div className="employee-shell">
      <a className="employee-skip" href="#employee-main">
        Skip to main content
      </a>
      <aside className="employee-sidebar">
        <Link className="employee-brand" href="/employee">
          Taskspace<span>EMPLOYEE WORKSPACE</span>
        </Link>
        <EmployeeNavigation />
        <p>
          Your work.
          <br />
          Clear next steps.
        </p>
      </aside>
      <div className="employee-body">
        <header>
          <div>
            <strong>{name}</strong>
            <span>EMPLOYEE</span>
          </div>
          <form action="/auth/logout" method="post">
            <button>Sign out</button>
          </form>
        </header>
        <main id="employee-main">{children}</main>
      </div>
    </div>
  );
}
