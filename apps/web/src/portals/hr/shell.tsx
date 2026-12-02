import Link from "next/link";
import type { ReactNode } from "react";
import { HrNavigation } from "./navigation";
export function HrShell({
  name,
  children,
}: {
  name: string;
  children: ReactNode;
}) {
  return (
    <div className="hr-shell">
      <a className="hr-skip" href="#hr-main">
        Skip to main content
      </a>
      <aside>
        <Link className="hr-brand" href="/hr">
          Taskspace<span>PEOPLE &amp; ORGANIZATION</span>
        </Link>
        <HrNavigation />
        <p>
          People connected.
          <br />
          Structure made clear.
        </p>
      </aside>
      <div className="hr-body">
        <header>
          <div>
            <strong>{name}</strong>
            <span>HR</span>
          </div>
          <form action="/auth/logout" method="post">
            <button>Sign out</button>
          </form>
        </header>
        <main id="hr-main">{children}</main>
      </div>
    </div>
  );
}
