import { NextRequest, NextResponse } from "next/server";
import { authConfig } from "@/shared/auth/config";
import { sameOrigin } from "@/shared/auth/policy";
import { currentSession } from "@/shared/auth/session";
import { accountEntry, AccountDenied } from "@/shared/api/account-entry";
import {
  administrationRequest,
  LifecycleChangeRejected,
} from "@/shared/api/account-administration";
import {
  ChangeEmploymentLifecycleDocument,
  TransferProjectOwnershipDocument,
} from "@/shared/api/generated";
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
    const actor = await accountEntry(session),
      body = await request.text();
    if (body.length > 8192)
      return NextResponse.json({ error: "Request too large" }, { status: 413 });
    const value = JSON.parse(body);
    if (
      !value ||
      typeof value !== "object" ||
      Object.keys(value).sort().join(",") !== "input,operation" ||
      !value.input ||
      typeof value.input !== "object" ||
      value.input.confirm !== true
    )
      return NextResponse.json(
        { error: "Confirm this change" },
        { status: 400 },
      );
    if (actor.companyRoles.length !== 1) throw new AccountDenied();
    if (value.operation === "lifecycle") {
      if (!["ADMIN", "HR"].includes(actor.companyRoles[0]))
        throw new AccountDenied();
      return NextResponse.json(
        (
          await administrationRequest(
            session,
            ChangeEmploymentLifecycleDocument,
            { input: value.input },
          )
        ).changeEmploymentLifecycle,
        { headers: { "Cache-Control": "no-store" } },
      );
    }
    if (value.operation === "handover") {
      if (!["ADMIN", "MANAGER"].includes(actor.companyRoles[0]))
        throw new AccountDenied();
      return NextResponse.json(
        (
          await administrationRequest(
            session,
            TransferProjectOwnershipDocument,
            { input: value.input },
          )
        ).transferProjectOwnership,
        { headers: { "Cache-Control": "no-store" } },
      );
    }
    return NextResponse.json({ error: "Invalid operation" }, { status: 400 });
  } catch (error) {
    if (error instanceof AccountDenied)
      return NextResponse.json({ error: "Access denied" }, { status: 403 });
    if (error instanceof SyntaxError)
      return NextResponse.json({ error: "Invalid request" }, { status: 400 });
    const reasons: Record<string, string> = {
      handover_incomplete:
        "Active responsibilities remain. Complete the work and reporting handover first.",
      admin_access_resolution_required:
        "ADMIN must resolve the account request first.",
      deactivation_incomplete:
        "ADMIN account deactivation is not yet complete.",
      provisioning_incomplete:
        "The account is not ready. ADMIN must complete provisioning first.",
      stale_employee:
        "The employment record changed. Refresh and review the current details.",
      stale_employment_case: "This case changed. Refresh before continuing.",
      stale_project:
        "This project changed. Refresh before transferring ownership.",
      employment_case_already_open:
        "This employee already has an open employment case.",
      access_request_pending:
        "The account request is still pending. Ask ADMIN to resolve or decline it.",
      ineligible_project_owner: "Choose an active MANAGER or ADMIN.",
      owner_unchanged: "Choose a different project owner.",
      reporting_cycle: "Reporting relationships cannot form a cycle.",
      inactive_or_invalid_structure:
        "Choose an active department and job title.",
    };
    return NextResponse.json(
      {
        error:
          error instanceof LifecycleChangeRejected
            ? (reasons[error.reason] ??
              "Change rejected. Refresh and check your current authority and the recorded outcome.")
            : "Employment services are unavailable. Check the recorded outcome before retrying.",
      },
      { status: error instanceof LifecycleChangeRejected ? 409 : 503 },
    );
  }
}
