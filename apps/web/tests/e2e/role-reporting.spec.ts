import { test, expect, type BrowserContext, type Page } from "@playwright/test";
import {
  ProjectAcceptance,
  appOrigin,
  registerProjectCleanup,
} from "./project-acceptance-support";

test.describe.configure({ mode: "serial" });
const run = new ProjectAcceptance();
run.diagnosticScope = "s20";
run.requiresReportCleanup = true;
let leader: BrowserContext | undefined,
  owner: BrowserContext | undefined,
  peer: BrowserContext | undefined;
let page: Page, ownerPage: Page, peerPage: Page;
let project: { id: string; version: number },
  unrelated: string,
  peerAccount: string;
let peerTask: { taskId: string; version: number },
  teamJob: string,
  employmentJob: string,
  peerJob: string;
const marker = () => `S20 report ${run.runId}`;
const ownTitle = () => `=S20 ${run.runId}`;
const teamTitle = () => `Leader task ${run.runId}`;
const reportQuery =
  "query($kind:String!,$id:ID){roleReport(kind:$kind,projectId:$id){scope totalRows metrics{label value} distribution{label value} rows{key cells} columns}}";
const queueQuery =
  "mutation($input:RequestReport!){requestReport(input:$input){id state}}";
async function check(stage: string, work: () => Promise<void>) {
  run.boundary = stage;
  run.checkpoint(test.info().project.name);
  try {
    await work();
  } catch (error) {
    run.diagnostic(error, test.info().project.name, stage);
    throw Error(`S20 boundary failed: ${stage}`);
  }
}
async function gql(
  context: BrowserContext,
  query: string,
  variables: Record<string, unknown> = {},
  identity = run.primary,
) {
  return run.graphql(context, query, variables, identity);
}
async function report(
  context: BrowserContext,
  identity = run.primary,
  id?: string,
  kind = "WORK",
) {
  const r = await gql(context, reportQuery, { kind, id: id ?? null }, identity);
  expect(!r.errors).toBe(true);
  return r.data.roleReport;
}
async function state() {
  const r = await gql(
    leader!,
    "query($id:ID!){projectTasks(id:$id){project{id version} tasks{id details{version}}}}",
    { id: project.id },
  );
  expect(!r.errors).toBe(true);
  return r.data.projectTasks;
}
async function appoint(accountId: string, responsibility: string) {
  const current = await state();
  const r = await gql(
    owner!,
    "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
    {
      input: {
        projectId: project.id,
        version: current.project.version,
        requestId: crypto.randomUUID(),
        action: "appoint",
        accountId,
        responsibility,
        duties: marker(),
        confirm: true,
      },
    },
    run.secondary,
  );
  expect(!r.errors).toBe(true);
  project.version = r.data.changeProjectMembership.version;
}
async function queue(
  context: BrowserContext,
  identity = run.primary,
  kind = "WORK",
  projectId?: string,
) {
  const r = await gql(
    context,
    queueQuery,
    {
      input: {
        requestId: crypto.randomUUID(),
        kind,
        projectId: projectId ?? null,
        confirm: true,
      },
    },
    identity,
  );
  expect(!r.errors).toBe(true);
  return r.data.requestReport.id as string;
}
async function completed(
  context: BrowserContext,
  id: string,
  identity = run.primary,
) {
  await expect
    .poll(
      async () => {
        const r = await gql(
          context,
          "query($id:ID!){reportJob(id:$id){state}}",
          { id },
          identity,
        );
        return r.errors ? "ACCESS_REJECTED" : r.data.reportJob.state;
      },
      { timeout: 30000, intervals: [300, 500, 1000] },
    )
    .toBe("SUCCEEDED");
}
async function csv(
  context: BrowserContext,
  id: string,
  identity = run.primary,
) {
  const r = await gql(
    context,
    "query($id:ID!){reportDownload(id:$id){csv}}",
    { id },
    identity,
  );
  expect(!r.errors).toBe(true);
  return r.data.reportDownload.csv as string;
}
async function responsive(target: Page) {
  expect(
    await target.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await expect(target.getByRole("main")).toBeVisible();
}

test.beforeAll(async () => {
  await check("owned report identities", async () => {
    await run.setup(true);
  });
});
test.beforeAll(async ({ browser }) => {
  await check(
    "owned manager leader and contributor report fixtures",
    async () => {
      leader = await browser.newContext({
        baseURL: appOrigin,
        viewport: test.info().project.use.viewport,
      });
      owner = await browser.newContext({
        baseURL: appOrigin,
        viewport: test.info().project.use.viewport,
      });
      peer = await browser.newContext({
        baseURL: appOrigin,
        viewport: test.info().project.use.viewport,
      });
      page = await leader.newPage();
      ownerPage = await owner.newPage();
      peerPage = await peer.newPage();
      await run.login(page);
      const deadline = await run.calendar(leader);
      async function create(
        context: BrowserContext,
        identity: typeof run.primary,
        name: string,
      ) {
        const preview = await gql(
          context,
          "mutation($input:ProjectPreviewInput!){previewProject(input:$input){previewId}}",
          { input: { name, objectives: marker(), deadlineDate: deadline } },
          identity,
        );
        expect(!preview.errors).toBe(true);
        const created = await gql(
          context,
          "mutation($input:CreateProjectInput!){createProject(input:$input){id version}}",
          {
            input: {
              previewId: preview.data.previewProject.previewId,
              requestId: crypto.randomUUID(),
              confirm: true,
            },
          },
          identity,
        );
        expect(!created.errors).toBe(true);
        return created.data.createProject;
      }
      unrelated = (await create(leader, run.primary, `Other ${marker()}`)).id;
      await run.login(ownerPage, run.secondary);
      project = await create(owner, run.secondary, marker());
      run.people("role", "EMPLOYEE");
      peerAccount = run.people("task_peer_inspect", run.peer.id).accountId;
      const appointed = await gql(
        owner,
        "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
        {
          input: {
            projectId: project.id,
            version: project.version,
            requestId: crypto.randomUUID(),
            accountId: run.runId,
            action: "appoint",
            responsibility: "LEADER",
            duties: marker(),
            confirm: true,
          },
        },
        run.secondary,
      );
      expect(!appointed.errors).toBe(true);
      await appoint(peerAccount, "CONTRIBUTOR");
      await run.login(peerPage, run.peer);
      for (const [title, assigneeId] of [
        [teamTitle(), run.runId],
        [ownTitle(), peerAccount],
      ]) {
        const current = await state();
        const made = await gql(
          leader,
          "mutation($input:ChangeTaskInput!){changeTask(input:$input){taskId version projectVersion}}",
          {
            input: {
              projectId: project.id,
              projectVersion: current.project.version,
              taskId: null,
              version: 0,
              action: "CREATE",
              requestId: crypto.randomUUID(),
              title,
              instructions: `Private instructions ${run.runId}`,
              acceptanceCriteria: marker(),
              assigneeId,
              reason: marker(),
              confirm: true,
            },
          },
        );
        expect(!made.errors).toBe(true);
        if (assigneeId === peerAccount) peerTask = made.data.changeTask;
      }
    },
  );
});
registerProjectCleanup(run, () => [
  [peer, run.peer],
  [leader, run.primary],
  [owner, run.secondary],
]);

test("S20 personal reports use own rows while explicit current leader reports include the team", async () => {
  await check("personal team counts and responsive charts", async () => {
    const personal = await report(leader!);
    expect(personal.scope).toBe("PERSONAL");
    expect(personal.totalRows).toBe(1);
    expect(JSON.stringify(personal).includes(ownTitle())).toBe(false);
    const team = await report(leader!, run.primary, project.id);
    expect(team.scope).toBe("TEAM");
    expect(team.totalRows).toBe(2);
    expect(
      team.distribution.reduce(
        (sum: number, p: { value: number }) => sum + p.value,
        0,
      ),
    ).toBe(2);
    await page.goto(`/projects/${project.id}/reports`);
    await expect(
      page.getByRole("heading", { name: "Team work report", exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("img", { name: /Task status distribution/ }),
    ).toBeVisible();
    await responsive(page);
  });
});

test("S20 queued CSV runs through the real worker with exact replay and spreadsheet-safe output", async () => {
  await check(
    "confirmed CSV enqueue real execution exact replay and download",
    async () => {
      await peerPage.goto("/employee/reports");
      await expect(
        peerPage.getByRole("heading", {
          name: "Personal work report",
          exact: true,
        }),
      ).toBeVisible();
      await peerPage
        .getByRole("checkbox", { name: "I confirm this report export." })
        .check();
      const pending = peerPage.waitForResponse(
        (r) =>
          new URL(r.url()).origin === appOrigin &&
          new URL(r.url()).pathname === "/reports/request" &&
          r.request().method() === "POST",
      );
      await peerPage
        .getByRole("button", { name: "Queue CSV report", exact: true })
        .click();
      const response = await pending;
      expect(response.status()).toBe(200);
      const id = (await response.json()).id;
      const input = response.request().postDataJSON();
      const replay = await peer!.request.post("/reports/request", {
        headers: { Origin: appOrigin },
        data: input,
      });
      expect(replay.status()).toBe(200);
      expect((await replay.json()).id).toBe(id);
      await completed(peer!, id, run.peer);
      const content = await csv(peer!, id, run.peer);
      expect(content.includes(`"'${ownTitle()}"`)).toBe(true);
      expect(content.includes(teamTitle())).toBe(false);
      expect(content.includes("Private instructions")).toBe(false);
      const actual = await peer!.request.get(`/reports/${id}/download`);
      expect(actual.status()).toBe(200);
      expect(actual.headers()["content-type"].startsWith("text/csv")).toBe(
        true,
      );
      expect(run.reports("inspect").jobs).toBe(1);
      await peerPage
        .getByRole("button", { name: "Refresh report status" })
        .click();
      await expect(
        peerPage.getByRole("link", { name: "Download CSV" }),
      ).toBeVisible();
      await responsive(peerPage);
      // Keep only an opaque owned job ID for the later reassignment check.
      peerJob = id;
    },
  );
});

test("S20 manager aggregation excludes unrelated projects and ADMIN can request its authorized report", async () => {
  await check("owner isolation and administrator report scope", async () => {
    const own = await report(owner!, run.secondary);
    expect(own.scope).toBe("OWNED_PROJECTS");
    expect(own.totalRows).toBe(2);
    const denied = await gql(
      owner!,
      reportQuery,
      { kind: "WORK", id: unrelated },
      run.secondary,
    );
    expect(denied.errors?.[0].extensions.code).toBe("FORBIDDEN");
    run.people("role", "ADMIN");
    try {
      const admin = await report(leader!);
      expect(admin.scope).toBe("COMPANY_WORK");
      expect(admin.totalRows >= 2).toBe(true);
    } finally {
      run.people("role", "EMPLOYEE");
    }
    teamJob = await queue(leader!, run.primary, "WORK", project.id);
    await completed(leader!, teamJob);
    expect((await csv(leader!, teamJob)).includes(ownTitle())).toBe(true);
  });
});

test("S20 reassignment removes access to an already generated personal export", async () => {
  await check(
    "current assignment rechecked on stored CSV download",
    async () => {
      const current = await state();
      const record = current.tasks.find(
        (t: { id: string }) => t.id === peerTask.taskId,
      );
      const changed = await gql(
        leader!,
        "mutation($input:ChangeTaskInput!){changeTask(input:$input){taskId version projectVersion}}",
        {
          input: {
            projectId: project.id,
            projectVersion: current.project.version,
            taskId: peerTask.taskId,
            version: record.details.version,
            action: "ASSIGN",
            requestId: crypto.randomUUID(),
            title: null,
            instructions: null,
            acceptanceCriteria: null,
            assigneeId: run.runId,
            reason: marker(),
            confirm: true,
          },
        },
      );
      expect(!changed.errors).toBe(true);
      const id = peerJob;
      const denied = await peer!.request.get(`/reports/${id}/download`);
      expect(denied.status()).toBe(403);
      expect((await report(peer!, run.peer)).totalRows).toBe(0);
      const list = await gql(
        peer!,
        "{reportJobs{items{rowCount title projectId}}}",
        {},
        run.peer,
      );
      expect(
        list.data.reportJobs.items.every(
          (j: { rowCount: null; title: null; projectId: null }) =>
            j.rowCount === null && j.title === null && j.projectId === null,
        ),
      ).toBe(true);
    },
  );
});

test("S20 leader demotion invalidates team CSV and same-origin confirmation remains required", async () => {
  await check("leader permission revocation and exact origin", async () => {
    // Reassignment changes the earlier team snapshot guard; make a current team snapshot before demotion.
    teamJob = await queue(leader!, run.primary, "WORK", project.id);
    await completed(leader!, teamJob);
    await appoint(run.runId, "CONTRIBUTOR");
    expect((await report(leader!, run.primary, project.id)).scope).toBe(
      "PERSONAL",
    );
    expect(
      (await leader!.request.get(`/reports/${teamJob}/download`)).status(),
    ).toBe(403);
    const cross = await leader!.request.post("/reports/request", {
      headers: { Origin: "https://outside.invalid" },
      data: {
        requestId: crypto.randomUUID(),
        kind: "WORK",
        projectId: null,
        confirm: true,
      },
    });
    expect(cross.status()).toBe(403);
  });
});

test("S20 HR receives basic employment reporting and never gains work authority", async () => {
  await check("HR employment-only aggregates and queued export", async () => {
    run.people("role", "HR");
    const hr = await report(leader!, run.primary, undefined, "EMPLOYMENT");
    expect(hr.scope).toBe("EMPLOYMENT");
    expect(hr.columns.join(",")).toBe("Employee,Department,Employment status");
    expect(JSON.stringify(hr).includes("@example.invalid")).toBe(false);
    const forbidden = await gql(leader!, reportQuery, {
      kind: "WORK",
      id: project.id,
    });
    expect(forbidden.errors?.[0].extensions.code).toBe("FORBIDDEN");
    await page.goto("/hr/reports");
    await expect(
      page.getByRole("heading", { name: "Employment report", exact: true }),
    ).toBeVisible();
    await responsive(page);
    employmentJob = await queue(leader!, run.primary, "EMPLOYMENT");
    await completed(leader!, employmentJob);
    const exported = await csv(leader!, employmentJob);
    expect(exported.includes("@example.invalid")).toBe(false);
    expect(exported.includes("Private instructions")).toBe(false);
  });
});

test("S20 current role changes reject old HR exports and private report fields are absent", async () => {
  await check(
    "current role before download and no permission token traversal",
    async () => {
      run.people("role", "EMPLOYEE");
      expect(
        (
          await leader!.request.get(`/reports/${employmentJob}/download`)
        ).status(),
      ).toBe(403);
      const invalid = await gql(
        leader!,
        '{roleReport(kind:"WORK"){guard}}',
        {},
      );
      expect(Boolean(invalid.errors)).toBe(true);
      await page.goto("/employee/reports");
      await expect(
        page.getByRole("heading", {
          name: "Personal work report",
          exact: true,
        }),
      ).toBeVisible();
      await responsive(page);
    },
  );
});
