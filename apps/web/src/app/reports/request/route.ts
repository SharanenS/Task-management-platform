import { NextRequest, NextResponse } from "next/server";
import { authConfig } from "@/shared/auth/config";
import { sameOrigin } from "@/shared/auth/policy";
import { currentSession } from "@/shared/auth/session";
import { accountEntry, AccountDenied } from "@/shared/api/account-entry";
import { administrationRequest } from "@/shared/api/account-administration";
import { QueueReportDocument } from "@/shared/api/generated";

export async function POST(request: NextRequest) {
  if (!sameOrigin(request.headers.get("origin"), authConfig().origin))
    return NextResponse.json({ error: "Request rejected" }, { status: 403 });
  try {
    const session = await currentSession();
    if (!session)
      return NextResponse.json({ error: "Sign in again" }, { status: 401 });
    await accountEntry(session);
    const body = await request.text();
    if (body.length > 4096)
      return NextResponse.json({ error: "Request too large" }, { status: 413 });
    const value = JSON.parse(body);
    if (
      !value ||
      typeof value !== "object" ||
      Object.keys(value).sort().join(",") !==
        "confirm,kind,projectId,requestId" ||
      value.confirm !== true
    )
      return NextResponse.json(
        { error: "Confirm the export" },
        { status: 400 },
      );
    const result = await administrationRequest(session, QueueReportDocument, {
      input: value,
    });
    return NextResponse.json(result.requestReport, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (error) {
    return NextResponse.json(
      { error: "Report request unavailable" },
      {
        status:
          error instanceof AccountDenied
            ? 403
            : error instanceof SyntaxError
              ? 400
              : 503,
      },
    );
  }
}
