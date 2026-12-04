import { currentSession } from "@/shared/auth/session";
import { accountEntry, AccountDenied } from "@/shared/api/account-entry";
import { administrationRequest } from "@/shared/api/account-administration";
import { DownloadReportDocument } from "@/shared/api/generated";

export async function GET(
  _request: Request,
  context: { params: Promise<{ id: string }> },
) {
  try {
    const session = await currentSession();
    if (!session) return new Response("Please sign in again.", { status: 401 });
    await accountEntry(session);
    const { id } = await context.params;
    if (!/^[0-9a-f-]{36}$/i.test(id))
      return new Response("Report unavailable.", { status: 404 });
    const result = (
      await administrationRequest(session, DownloadReportDocument, { id })
    ).reportDownload;
    if (!/^dailygo-report-[0-9a-f-]{36}\.csv$/.test(result.filename))
      throw new Error("Invalid export");
    return new Response(result.csv, {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="${result.filename}"`,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
      },
    });
  } catch (error) {
    return new Response(
      "Report unavailable. Check current access, status and expiry.",
      {
        status: error instanceof AccountDenied ? 403 : 503,
        headers: { "Cache-Control": "no-store" },
      },
    );
  }
}
