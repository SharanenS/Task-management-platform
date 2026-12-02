import { NextRequest, NextResponse } from "next/server";
import { authConfig } from "@/shared/auth/config";
import { sameOrigin } from "@/shared/auth/policy";
import { currentSession } from "@/shared/auth/session";
import { accountEntry, AccountDenied } from "@/shared/api/account-entry";
import {
  administrationRequest,
  HrChangeRejected,
} from "@/shared/api/account-administration";
import { ChangeHrEmploymentDocument } from "@/shared/api/generated";
export async function POST(request: NextRequest) {
  if (!sameOrigin(request.headers.get("origin"), authConfig().origin))
    return NextResponse.json({ error: "Request rejected" }, { status: 403 });
  try {
    const session = await currentSession();
    if (!session)
      return NextResponse.json(
        { error: "Please sign in again" },
        { status: 401 },
      );
    if ((await accountEntry(session)).companyRoles[0] !== "HR")
      throw new AccountDenied();
    const body = await request.text();
    if (body.length > 8192)
      return NextResponse.json({ error: "Request too large" }, { status: 413 });
    const value = JSON.parse(body);
    if (
      !value ||
      typeof value !== "object" ||
      Object.keys(value).sort().join(",") !== "confirm,input" ||
      value.confirm !== true
    )
      return NextResponse.json(
        { error: "Confirm this employment change" },
        { status: 400 },
      );
    return NextResponse.json(
      (
        await administrationRequest(session, ChangeHrEmploymentDocument, {
          input: { ...value.input, confirm: true },
        })
      ).changeHrEmployment,
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch (error) {
    if (error instanceof AccountDenied)
      return NextResponse.json({ error: "Access denied" }, { status: 403 });
    if (error instanceof SyntaxError)
      return NextResponse.json({ error: "Invalid request" }, { status: 400 });
    const messages: Record<string, string> = {
      reporting_cycle: "Reporting relationships cannot form a cycle.",
      duplicate_structure_name:
        "This name already exists in the company structure.",
      structure_in_use:
        "This structure is used by an active employee and cannot be archived.",
      inactive_manager: "Choose an active reporting manager.",
      inactive_or_invalid_structure:
        "Choose an active department and job title.",
      stale_employee: "This employee record changed. Refresh before editing.",
      stale_structure: "This structure changed. Refresh before editing.",
      employee_edit_unavailable:
        "This employment edit is unavailable. Contact your administrator.",
    };
    return NextResponse.json(
      {
        error:
          error instanceof HrChangeRejected
            ? (messages[error.reason] ??
              "Change rejected. Refresh and check the record and your current access.")
            : "People services are unavailable. Check the recorded outcome before retrying.",
      },
      { status: error instanceof HrChangeRejected ? 409 : 503 },
    );
  }
}
