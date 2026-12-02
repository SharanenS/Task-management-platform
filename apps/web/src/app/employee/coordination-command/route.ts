import { NextRequest, NextResponse } from "next/server";
import { sameOrigin } from "@/shared/auth/policy";
import { authConfig } from "@/shared/auth/config";
import { currentSession } from "@/shared/auth/session";
import { accountEntry, AccountDenied } from "@/shared/api/account-entry";
import {
  administrationRequest,
  ProjectChangeRejected,
} from "@/shared/api/account-administration";
import { RespondCoordinationDocument } from "@/shared/api/generated";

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
    if ((await accountEntry(session)).companyRoles[0] !== "EMPLOYEE")
      throw new AccountDenied();
    const text = await request.text();
    if (text.length > 12000)
      return NextResponse.json({ error: "Request too large" }, { status: 413 });
    const result = await administrationRequest(
      session,
      RespondCoordinationDocument,
      { input: JSON.parse(text) },
    );
    return NextResponse.json(result.respondCoordination, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (error) {
    const status =
      error instanceof AccountDenied
        ? 403
        : error instanceof SyntaxError
          ? 400
          : error instanceof ProjectChangeRejected
            ? 409
            : 503;
    return NextResponse.json(
      {
        error:
          "Response unavailable. Refresh and verify current access and recorded outcome.",
      },
      { status },
    );
  }
}
