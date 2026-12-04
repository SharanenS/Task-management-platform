import { test, expect, type BrowserContext } from "@playwright/test";
import { execFileSync } from "node:child_process";
import {
  ProjectAcceptance,
  appOrigin,
  registerProjectCleanup,
} from "./project-acceptance-support";

test.describe.configure({ mode: "serial" });
const run = new ProjectAcceptance();
run.diagnosticScope = "s20";
run.requiresReportCleanup = true;
let context: BrowserContext | undefined;
let stopped: string | undefined;
const targets = new Map<string, string>();
function docker(args: string[], input?: string) {
  try {
    return execFileSync("docker", args, {
      input,
      encoding: "utf8",
      stdio: ["pipe", "pipe", "pipe"],
    }).trim();
  } catch {
    throw Error(
      "Report recovery Docker boundary failed; private diagnostics omitted",
    );
  }
}
function target(service: string) {
  if (!["report-broker", "report-publisher", "report-worker"].includes(service))
    throw Error("Unapproved report recovery target");
  const id = docker([
    "ps",
    "-aq",
    "--filter",
    "label=com.docker.compose.project=taskspace-portals-development",
    "--filter",
    `label=com.docker.compose.service=${service}`,
  ]);
  expect(/^[a-f0-9]{12,64}$/.test(id)).toBe(true);
  const item = JSON.parse(docker(["inspect", id]))[0];
  expect(item.Config.Labels["com.docker.compose.project"]).toBe(
    "taskspace-portals-development",
  );
  expect(item.Config.Labels["com.docker.compose.service"]).toBe(service);
  expect(item.State.Running && item.State.Health.Status === "healthy").toBe(
    true,
  );
  expect(Object.keys(item.HostConfig.PortBindings ?? {})).toHaveLength(0);
  targets.set(service, id);
  return id;
}
function stop(service: string) {
  stopped = target(service);
  docker(["stop", "--time", "5", stopped]);
  expect(docker(["inspect", stopped, "--format", "{{.State.Running}}"])).toBe(
    "false",
  );
}
async function restore() {
  if (!stopped) return;
  const id = stopped;
  docker(["start", id]);
  await expect
    .poll(
      () => docker(["inspect", id, "--format", "{{.State.Health.Status}}"]),
      { timeout: 40000 },
    )
    .toBe("healthy");
  stopped = undefined;
}
async function gql(query: string, variables: Record<string, unknown> = {}) {
  return run.graphql(context!, query, variables);
}
async function queue() {
  const result = await gql(
    "mutation($input:RequestReport!){requestReport(input:$input){id state}}",
    {
      input: {
        requestId: crypto.randomUUID(),
        kind: "WORK",
        projectId: null,
        confirm: true,
      },
    },
  );
  expect(!result.errors).toBe(true);
  return result.data.requestReport.id as string;
}
function inspect(id: string, redeliver = false) {
  return JSON.parse(
    docker(
      [
        "exec",
        "-i",
        run.container("jobs"),
        "python",
        "-c",
        `
import json,os,sys
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from jobs.models import ExportJob,ReportOutbox
v=json.load(sys.stdin)
with Session(create_engine(os.environ['JOBS_DATABASE_URL'],hide_parameters=True)) as s:
 j=s.get(ExportJob,v['id']);assert j and j.subject==v['subject'] and j.issuer=='http://127.0.0.1:8180/realms/taskspace-portals'
 b=s.get(ReportOutbox,j.id);assert b
 count=len(s.scalars(select(ExportJob.id).where(ExportJob.request_id==j.request_id)).all())
 print(json.dumps({'state':j.state,'attempts':j.attempts,'csvPresent':j.csv is not None,'published':b.published_at is not None,'exactRequestRows':count}))
if v['redeliver']:
 from jobs.worker import app
 for _ in range(2):app.send_task('dailygo.report.generate',args=[v['id']])
`,
      ],
      JSON.stringify({ id, subject: run.primary.id, redeliver }),
    ),
  );
}
async function complete(id: string) {
  await expect
    .poll(() => inspect(id).state, { timeout: 30000, intervals: [500, 1000] })
    .toBe("SUCCEEDED");
  expect(inspect(id).exactRequestRows).toBe(1);
  const result = await gql("query($id:ID!){reportDownload(id:$id){csv}}", {
    id,
  });
  expect(
    !result.errors && typeof result.data.reportDownload.csv === "string",
  ).toBe(true);
}
async function boundary(name: string, work: () => Promise<void>) {
  run.boundary = name;
  run.checkpoint("desktop");
  try {
    await work();
  } catch (error) {
    run.diagnostic(error, "desktop", name);
    throw Error(`S20 report recovery failed: ${name}`);
  }
}
test.beforeAll(async ({ browser }) => {
  if (
    process.env.S20_REPORT_RECOVERY !== "1" ||
    test.info().project.name !== "desktop"
  )
    throw Error("Explicit desktop report recovery opt-in required");
  for (const service of ["report-broker", "report-publisher", "report-worker"])
    target(service);
  await run.setup(true);
  context = await browser.newContext({ baseURL: appOrigin });
  await run.login(await context.newPage());
});
// Restoration gets its own hook budget even when a probe fails or times out.
test.afterEach(async () => {
  await restore();
});
test.afterAll(async () => {
  await restore();
  for (const [service, id] of targets) expect(target(service)).toBe(id);
});
registerProjectCleanup(run, () => [[context, run.primary]]);

test("S20 broker outage retains outbox work and redelivery produces one export", async () => {
  await boundary("broker retention and duplicate execution", async () => {
    stop("report-broker");
    let id: string;
    try {
      id = await queue();
      const row = inspect(id);
      expect(
        row.state === "PENDING" &&
          !row.csvPresent &&
          !row.published &&
          row.attempts === 0,
      ).toBe(true);
      const live = await gql('{roleReport(kind:"WORK"){scope}}');
      expect(!live.errors).toBe(true);
    } finally {
      await restore();
    }
    await complete(id!);
    inspect(id!, true);
    await expect
      .poll(
        () => {
          const rows = docker([
            "exec",
            targets.get("report-broker")!,
            "rabbitmqctl",
            "list_queues",
            "-p",
            "dailygo_reports",
            "name",
            "messages_ready",
            "messages_unacknowledged",
            "--formatter=json",
          ]);
          return JSON.parse(rows)
            .filter((q: { name: string }) => q.name === "dailygo.reports.v1")
            .every(
              (q: {
                messages_ready: number;
                messages_unacknowledged: number;
              }) => q.messages_ready === 0 && q.messages_unacknowledged === 0,
            );
        },
        { timeout: 15000 },
      )
      .toBe(true);
    const row = inspect(id!);
    expect(
      row.state === "SUCCEEDED" &&
        row.attempts === 1 &&
        row.exactRequestRows === 1,
    ).toBe(true);
  });
});
test("S20 publisher outage preserves an unpublished request until restoration", async () => {
  await boundary("publisher outbox retention", async () => {
    stop("report-publisher");
    let id: string;
    try {
      id = await queue();
      const row = inspect(id);
      expect(
        row.state === "PENDING" &&
          !row.published &&
          !row.csvPresent &&
          row.attempts === 0,
      ).toBe(true);
    } finally {
      await restore();
    }
    await complete(id!);
  });
});
test("S20 worker outage retains confirmed queued work until restoration", async () => {
  await boundary("worker queued delivery", async () => {
    stop("report-worker");
    let id: string;
    try {
      id = await queue();
      await expect.poll(() => inspect(id).published).toBe(true);
      const row = inspect(id);
      expect(
        row.state === "PENDING" && !row.csvPresent && row.attempts === 0,
      ).toBe(true);
    } finally {
      await restore();
    }
    await complete(id!);
  });
});
test("S20 worker rechecks revoked report authority before generating a queued result", async () => {
  await boundary("revocation before execution", async () => {
    stop("report-worker");
    let id: string;
    try {
      id = await queue();
      await expect.poll(() => inspect(id).published).toBe(true);
      run.people("role", "HR");
      const denied = await gql("query($id:ID!){reportDownload(id:$id){csv}}", {
        id,
      });
      expect(Boolean(denied.errors?.length)).toBe(true);
    } finally {
      await restore();
    }
    try {
      await expect
        .poll(() => inspect(id!).state, { timeout: 30000 })
        .toBe("DENIED");
      expect(inspect(id!).csvPresent).toBe(false);
    } finally {
      run.people("role", "ADMIN");
    }
  });
});
