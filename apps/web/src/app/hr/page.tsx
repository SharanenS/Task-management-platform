import Link from "next/link";
import { requireHr } from "@/portals/hr/server";
export default async function Page() {
  await requireHr();
  return (
    <>
      <p className="hr-kicker">PEOPLE &amp; ORGANIZATION</p>
      <h1>People workspace</h1>
      <p>
        Keep employee records and company structure clear, current and
        connected.
      </p>
      <div className="hr-grid">
        <section className="hr-panel">
          <h2>Employee directory</h2>
          <p>
            Manage basic employment profiles and reporting relationships,
            including people who do not yet have a login.
          </p>
          <Link href="/hr/employees">Open employee directory</Link>
        </section>
        <section className="hr-panel">
          <h2>Company structure</h2>
          <p>
            Maintain departments and job titles. Reporting relationships and
            employment titles do not grant application permissions.
          </p>
          <Link href="/hr/organization">Open company structure</Link>
        </section>
      </div>
      <section className="hr-panel">
        <h2>Your HR responsibilities</h2>
        <p>
          Account creation, linking, access changes and password actions remain
          with your administrator. Project access is separate from your company
          role.
        </p>
        <Link href="/hr/profile">View my employment profile</Link>
      </section>
    </>
  );
}
