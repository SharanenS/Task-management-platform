import { NextRequest, NextResponse } from "next/server";
import { sameOrigin } from "@/shared/auth/policy";
import { authConfig } from "@/shared/auth/config";
import { currentSession } from "@/shared/auth/session";
import { accountEntry, AccountDenied } from "@/shared/api/account-entry";
import {
  administrationRequest,
  ProjectChangeRejected,
} from "@/shared/api/account-administration";
import {
  RequestExtensionDocument,
  AssessExtensionDocument,
  PreviewOwnerDeadlineDocument,
  DecideExtensionDocument,
} from "@/shared/api/generated";

export async function POST(request: NextRequest) {
  if (!sameOrigin(request.headers.get("origin"), authConfig().origin))
    return NextResponse.json({ error: "Request rejected" }, { status: 403 });
  if (Number(request.headers.get("content-length") ?? 0) > 40000)
    return NextResponse.json(
      { error: "Request is too large" },
      { status: 413 },
    );
  try {
    const session = await currentSession();
    if (!session)
      return NextResponse.json(
        { error: "Please sign in again" },
        { status: 401 },
      );
    const actor = await accountEntry(session);
    if (!["EMPLOYEE", "MANAGER", "ADMIN"].includes(actor.companyRoles[0]))
      throw new AccountDenied();
    const value = await request.json();
    if (value.action === "request") {
      if (actor.companyRoles[0] !== "EMPLOYEE") throw new AccountDenied();
      const result = await administrationRequest(
        session,
        RequestExtensionDocument,
        {
          input: value.input,
        },
      );
      return NextResponse.json(result.requestExtension, {
        headers: { "Cache-Control": "no-store" },
      });
    }
    if (value.action === "assess") {
      const result = await administrationRequest(
        session,
        AssessExtensionDocument,
        { input: value.input },
      );
      return NextResponse.json(result.assessExtension, {
        headers: { "Cache-Control": "no-store" },
      });
    }
    if (value.action === "owner-preview") {
      if (!["MANAGER", "ADMIN"].includes(actor.companyRoles[0]))
        throw new AccountDenied();
      const result = await administrationRequest(
        session,
        PreviewOwnerDeadlineDocument,
        { input: value.input },
      );
      return NextResponse.json(result.previewOwnerDeadline, {
        headers: { "Cache-Control": "no-store" },
      });
    }
    if (value.action === "decide") {
      const result = await administrationRequest(
        session,
        DecideExtensionDocument,
        { input: value.input },
      );
      return NextResponse.json(result.decideExtension, {
        headers: { "Cache-Control": "no-store" },
      });
    }
    return NextResponse.json({ error: "Invalid action" }, { status: 400 });
  } catch (error) {
    if (error instanceof AccountDenied)
      return NextResponse.json({ error: "Access denied" }, { status: 403 });
    if (error instanceof SyntaxError)
      return NextResponse.json({ error: "Invalid request" }, { status: 400 });
    if (error instanceof ProjectChangeRejected) {
      const messages: Record<string, string> = {
        explicit_self_extension_required:
          "Explicitly confirm approval of your own extension. This is recorded as self-approval.",
        explicit_fallback_required:
          "An active extension-scoped absence record is required for fallback approval.",
        owner_deadline_decision_required:
          "This impact needs an owner or administrator deadline decision.",
        extension_assessment_required:
          "Impact is unknown or stale. Assess again before approving; the request stays pending.",
        stale_extension:
          "The task, project or request changed. Refresh and assess current impact.",
        extension_assignment_changed:
          "The original assignment changed. This request cannot authorize a different assignee.",
        extension_already_pending:
          "This task already has a pending extension request.",
        extension_not_actionable:
          "Extensions require a scheduled pending or in-progress task.",
      };
      return NextResponse.json(
        {
          error:
            messages[error.reason] ??
            "Request rejected. Refresh and check your current extension authority and confirmation.",
        },
        { status: 409 },
      );
    }
    return NextResponse.json(
      {
        error:
          "Extension services are unavailable. Check the recorded outcome before retrying.",
      },
      { status: 503 },
    );
  }
}
