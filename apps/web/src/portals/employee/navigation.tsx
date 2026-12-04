"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
export function EmployeeNavigation() {
  const path = usePathname();
  return (
    <nav aria-label="Employee workspace">
      {[
        { href: "/employee/reports", label: "Reports" },
        { href: "/employee", label: "Overview" },
        { href: "/employee/projects", label: "Assigned projects" },
      ].map((item) => (
        <Link
          key={item.href}
          href={item.href}
          aria-current={
            (
              item.href === "/employee"
                ? path === item.href
                : path.startsWith(item.href)
            )
              ? "page"
              : undefined
          }
        >
          {item.label}
        </Link>
      ))}
    </nav>
  );
}
