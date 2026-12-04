"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
export function HrNavigation() {
  const path = usePathname();
  return (
    <nav aria-label="HR workspace">
      {[
        ["/hr/reports", "Reports"],
        ["/hr", "Overview"],
        ["/hr/employees", "Employee directory"],
        ["/hr/organization", "Company structure"],
        ["/hr/lifecycle", "Employment lifecycle"],
        ["/hr/profile", "My employment profile"],
      ].map(([href, label]) => (
        <Link
          key={href}
          href={href}
          aria-current={
            (href === "/hr" ? path === href : path.startsWith(href))
              ? "page"
              : undefined
          }
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
