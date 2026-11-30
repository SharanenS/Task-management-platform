import { test, expect, type BrowserContext, type Page } from "@playwright/test";
import {
  ProjectAcceptance,
  appOrigin,
  registerProjectCleanup,
} from "./project-acceptance-support";

test.describe.configure({ mode: "serial" });
const run = new ProjectAcceptance();
let owner: BrowserContext;
let member: BrowserContext;
let memberPage: Page;
let leader: BrowserContext;
let ownerPage: Page;
let page: Page;
let project: { id: string; version: number };
let leaderId: string;
let contributorId: string;

const query =
  "query($id:ID!){projectTasks(id:$id){canPlan project{id version} tasks{id title status assigneeName details{instructions acceptanceCriteria version assigneeId history{id action before after}}}}}";
const mutation =
  "mutation($input:ChangeTaskInput!){changeTask(input:$input){taskId version projectVersion}}";
async function check(stage: string, work: () => Promise<void>) {
  run.boundary = stage;
  run.checkpoint(test.info().project.name);
  try {
    await work();
  } catch (error) {
    run.diagnostic(error, test.info().project.name);
    throw new Error(`S14 boundary failed: ${run.boundary}`);
  }
}
async function state(context = leader, identity = run.primary) {
  const result = await run.graphql(
    context,
    query,
    { id: project.id },
    identity,
  );
  expect(result.errors).toBeUndefined();
  return result.data.projectTasks;
}
async function ownerGraphql(
  document: string,
  variables: Record<string, unknown>,
) {
  return run.graphql(owner, document, variables, run.secondary);
}
let identitiesReady = false;
let projectReady = false;
test.beforeAll(async () => {
  run.diagnosticScope = "s14";
  await check("owned disposable identities", async () => {
    await run.setup(true);
    identitiesReady = true;
  });
});
test.beforeAll(async ({ browser }) => {
  await check(
    "owned manager project and employee leader appointment",
    async () => {
      if (!identitiesReady)
        throw new Error("Identity preparation did not complete");
      owner = await browser.newContext({
        baseURL: "http://127.0.0.1:3020",
        viewport: test.info().project.use.viewport,
      });
      leader = await browser.newContext({
        timezoneId: "America/Los_Angeles",
        baseURL: "http://127.0.0.1:3020",
        viewport: test.info().project.use.viewport,
      });
      member = await browser.newContext({
        baseURL: "http://127.0.0.1:3020",
        viewport: test.info().project.use.viewport,
      });
      memberPage = await member.newPage();
      ownerPage = await owner.newPage();
      page = await leader.newPage();
      run.boundary = "fixture administrator sign-in and calendar";
      run.checkpoint(test.info().project.name);
      await run.login(page);
      const deadline = await run.calendar(leader);
      run.boundary = "owned manager sign-in and project creation";
      run.checkpoint(test.info().project.name);
      await run.login(ownerPage, run.secondary);
      const preview = await ownerGraphql(
        "mutation($input:ProjectPreviewInput!){previewProject(input:$input){previewId}}",
        {
          input: {
            name: `Task breakdown ${run.runId}`,
            objectives: "Owned S14 acceptance",
            deadlineDate: deadline,
          },
        },
      );
      expect(preview.errors).toBeUndefined();
      const created = await ownerGraphql(
        "mutation($input:CreateProjectInput!){createProject(input:$input){id version}}",
        {
          input: {
            requestId: crypto.randomUUID(),
            previewId: preview.data.previewProject.previewId,
            confirm: true,
          },
        },
      );
      expect(created.errors).toBeUndefined();
      project = created.data.createProject;
      run.boundary = "owned employee leader appointment";
      run.checkpoint(test.info().project.name);
      run.people("role", "EMPLOYEE");
      leaderId = run.runId;
      contributorId = run.people("task_peer_inspect", run.peer.id).accountId;
      const appointed = await ownerGraphql(
        "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
        {
          input: {
            projectId: project.id,
            version: project.version,
            requestId: crypto.randomUUID(),
            accountId: leaderId,
            action: "appoint",
            responsibility: "LEADER",
            duties: `Owned S14 leader ${run.runId}`,
            confirm: true,
          },
        },
      );
      expect(appointed.errors).toBeUndefined();
      project.version = appointed.data.changeProjectMembership.version;
      projectReady = true;
    },
  );
});
test.beforeAll(async () => {
  await check("owned employee contributor appointment", async () => {
    if (!projectReady) throw new Error("Project preparation did not complete");
    const appointed = await ownerGraphql(
      "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
      {
        input: {
          projectId: project.id,
          version: project.version,
          requestId: crypto.randomUUID(),
          accountId: contributorId,
          action: "appoint",
          responsibility: "CONTRIBUTOR",
          duties: `Owned contributor ${run.runId}`,
          confirm: true,
        },
      },
    );
    expect(appointed.errors).toBeUndefined();
    project.version = appointed.data.changeProjectMembership.version;
    await run.login(memberPage, run.peer);
  });
});
registerProjectCleanup(run, () => [
  [member, run.peer],
  [leader, run.primary],
  [owner, run.secondary],
]);

async function createScheduled(
  title: string,
  assigneeId: string,
  prerequisites: string[] = [],
  requestedStart = "2030-01-02",
) {
  const current = await state();
  const changed = await run.graphql(
    leader,
    mutation,
    {
      input: {
        projectId: project.id,
        projectVersion: current.project.version,
        taskId: null,
        version: 0,
        requestId: crypto.randomUUID(),
        action: "CREATE",
        title,
        instructions: `Private review instructions ${title}`,
        acceptanceCriteria: `Private review criteria ${title}`,
        assigneeId,
        reason: `Owned S14 task ${run.runId}`,
        confirm: true,
      },
    },
    run.primary,
  );
  expect(changed.errors).toBeUndefined();
  const task = changed.data.changeTask;
  const preview = await run.graphql(
    leader,
    "mutation($input:PreviewTaskScheduleInput!){previewTaskSchedule(input:$input){previewId}}",
    {
      input: {
        projectId: project.id,
        taskId: task.taskId,
        projectVersion: task.projectVersion,
        version: task.version,
        requestedStart,
        duration: 1,
        prerequisites,
        reason: `Owned S14 past working-day window ${run.runId}`,
      },
    },
    run.primary,
  );
  expect(preview.errors).toBeUndefined();
  const saved = await run.graphql(
    leader,
    "mutation($input:CommitTaskScheduleInput!){commitTaskSchedule(input:$input){projectVersion}}",
    {
      input: {
        projectId: project.id,
        previewId: preview.data.previewTaskSchedule.previewId,
        requestId: crypto.randomUUID(),
        confirm: true,
      },
    },
    run.primary,
  );
  expect(saved.errors).toBeUndefined();
  return task.taskId as string;
}

const extensionQuery =
  "query($id:ID!){projectExtensions(id:$id,page:0){project{id version} requests{id taskId version status assessmentId assessmentState forecastAt impact decisionOutcome selfApproval fallbackId}}}";
const requestMutation =
  "mutation($input:RequestExtensionInput!){requestExtension(input:$input){extensionId version}}";
const decisionMutation =
  "mutation($input:DecideExtensionInput!){decideExtension(input:$input){extensionId version}}";
async function extensions(context = leader, identity = run.primary) {
  const result = await run.graphql(
    context,
    extensionQuery,
    { id: project.id },
    identity,
  );
  expect(result.errors).toBeUndefined();
  return result.data.projectExtensions;
}
async function request(
  id: string,
  days: number,
  context = member,
  identity = run.peer,
) {
  const current = await state(context, identity);
  const task = current.tasks.find((t: { id: string }) => t.id === id);
  const value = {
    projectId: project.id,
    taskId: id,
    projectVersion: current.project.version,
    version: task.details.version,
    requestId: crypto.randomUUID(),
    days,
    reason: `Owned S14 extension ${run.runId}`,
    confirm: true,
  };
  const result = await run.graphql(
    context,
    requestMutation,
    { input: value },
    identity,
  );
  expect(result.errors).toBeUndefined();
  return result.data.requestExtension;
}
async function action(
  title: string,
  kind: "request" | "assess" | "decide",
  options: { owner?: boolean; self?: boolean; outcome?: string } = {},
) {
  const target = options.owner ? ownerPage : page;
  await target.goto(
    `${options.owner ? "/manager/projects" : "/projects"}/${project.id}/extensions`,
  );
  const article = target
    .locator("article")
    .filter({ has: target.getByRole("heading", { name: title, exact: true }) });
  const label = {
    request: "Request additional working days",
    assess: "Assess extension impact",
    decide: "Record extension decision",
  }[kind];
  const form = article.getByRole("group", { name: label, exact: true });
  if (kind === "request")
    await form.getByLabel("Additional working days", { exact: true }).fill("1");
  if (kind === "assess")
    await form
      .getByLabel("Affected team context", { exact: true })
      .fill(`Owned team ${run.runId}`);
  await form
    .getByRole("textbox", { name: /Assessment follow-up reason|^Reason$/ })
    .fill(`Owned S14 reason ${run.runId}`);
  if (options.outcome)
    await form
      .getByRole("combobox", { name: "Decision", exact: true })
      .selectOption(options.outcome);
  await form
    .getByRole("checkbox", {
      name: "I reviewed this request and its impact and confirm this action.",
      exact: true,
    })
    .check();
  if (options.self)
    await form
      .getByRole("checkbox", { name: /I explicitly approve my own extension/ })
      .check();
  const response = target.waitForResponse(
    (r) =>
      new URL(r.url()).origin === appOrigin &&
      new URL(r.url()).pathname === "/projects/extension-command" &&
      r.request().method() === "POST",
  );
  const loaded = target.waitForEvent("load");
  await form.getByRole("button", { name: label, exact: true }).click();
  expect((await response).status()).toBe(200);
  await loaded;
}
let ownTask: string;
let contributorTask: string;
const ownTitle = `S14 own task ${run.runId}`;
const contributorTitle = `S14 contributor task ${run.runId}`;

test("S14 leader requests assesses and explicitly self approves through the UI", async () => {
  await check(
    "leader own extension request assessment and explicit self approval",
    async () => {
      ownTask = await createScheduled(ownTitle, leaderId);
      await action(ownTitle, "request");
      expect((await extensions()).requests[0].status).toBe("PENDING");
      await action(ownTitle, "assess");
      const workspace = await extensions();
      const row = workspace.requests[0];
      const denied = await run.graphql(
        leader,
        decisionMutation,
        {
          input: {
            projectId: project.id,
            extensionId: row.id,
            assessmentId: row.assessmentId,
            projectVersion: workspace.project.version,
            version: row.version,
            requestId: crypto.randomUUID(),
            outcome: "APPROVE",
            reason: `Owned ${run.runId}`,
            selfConfirm: false,
            ownerPreviewId: null,
            confirm: true,
          },
        },
        run.primary,
      );
      expect(denied.errors[0].extensions.reason).toBe(
        "explicit_self_extension_required",
      );
      await action(ownTitle, "decide", { self: true });
      const done = (await extensions()).requests[0];
      expect(done.status).toBe("APPROVED");
      expect(done.selfApproval).toBe(true);
    },
  );
});
test("S14 contributor extension preserves original schedule and rejects stale assessment", async () => {
  await check(
    "contributor duration revision stale assessment and retained original",
    async () => {
      contributorTask = await createScheduled(contributorTitle, contributorId);
      const receipt = await request(contributorTask, 1);
      await action(contributorTitle, "assess");
      const assessed = await extensions();
      const row = assessed.requests.find(
        (r: { id: string }) => r.id === receipt.extensionId,
      );
      await createScheduled(`S14 independent path ${run.runId}`, leaderId);
      const stale = await run.graphql(
        leader,
        decisionMutation,
        {
          input: {
            projectId: project.id,
            extensionId: row.id,
            assessmentId: row.assessmentId,
            projectVersion: assessed.project.version,
            version: row.version,
            requestId: crypto.randomUUID(),
            outcome: "APPROVE",
            reason: `Owned ${run.runId}`,
            selfConfirm: false,
            ownerPreviewId: null,
            confirm: true,
          },
        },
        run.primary,
      );
      expect(stale.errors[0].extensions.reason).toBe("stale_extension");
      await action(contributorTitle, "assess");
      await action(contributorTitle, "decide");
      const schedules = await run.graphql(
        leader,
        "query($id:ID!){projectSchedule(id:$id){tasks{plan{id duration dueAt} original{dueAt}}}}",
        { id: project.id },
        run.primary,
      );
      expect(schedules.errors).toBeUndefined();
      const task = schedules.data.projectSchedule.tasks.find(
        (t: { plan: { id: string } }) => t.plan.id === contributorTask,
      );
      expect(task.plan.duration).toBe(2);
      expect(task.plan.dueAt).not.toBe(task.original.dueAt);
    },
  );
});
test("S14 owner fallback requires explicit extension scope and revocation is immediate", async () => {
  await check(
    "within-deadline explicit owner fallback and revocation",
    async () => {
      const title = `S14 fallback task ${run.runId}`;
      const id = await createScheduled(title, contributorId);
      await request(id, 1);
      await action(title, "assess");
      const workspace = await extensions();
      const row = workspace.requests.find(
        (r: { taskId: string }) => r.taskId === id,
      );
      const input = {
        projectId: project.id,
        extensionId: row.id,
        assessmentId: row.assessmentId,
        projectVersion: workspace.project.version,
        version: row.version,
        requestId: crypto.randomUUID(),
        outcome: "APPROVE",
        reason: `Owned S14 fallback ${run.runId}`,
        selfConfirm: false,
        ownerPreviewId: null,
        confirm: true,
      };
      const denied = await ownerGraphql(decisionMutation, { input });
      expect(denied.errors[0].extensions.code).toBe("FORBIDDEN");
      const record = await ownerGraphql(
        "mutation($input:RecordReviewFallbackInput!){recordReviewFallback(input:$input){id}}",
        {
          input: {
            projectId: project.id,
            projectVersion: workspace.project.version,
            requestId: crypto.randomUUID(),
            leaderId,
            scope: "EXTENSIONS",
            reason: `Owned S14 absence ${run.runId}`,
            startsAt: new Date(Date.now() - 60000).toISOString(),
            endsAt: new Date(Date.now() + 600000).toISOString(),
            confirm: true,
          },
        },
      );
      expect(record.errors).toBeUndefined();
      const accepted = await ownerGraphql(decisionMutation, { input });
      expect(accepted.errors).toBeUndefined();
      const done = (await extensions()).requests.find(
        (r: { taskId: string }) => r.taskId === id,
      );
      expect(done.fallbackId).toBe(record.data.recordReviewFallback.id);
      expect(done.selfApproval).toBe(false);
      const revoked = await ownerGraphql(
        "mutation($input:RevokeReviewFallbackInput!){revokeReviewFallback(input:$input){id}}",
        {
          input: {
            projectId: project.id,
            recordId: record.data.recordReviewFallback.id,
            requestId: crypto.randomUUID(),
            reason: `Owned S14 returned ${run.runId}`,
            confirm: true,
          },
        },
      );
      expect(revoked.errors).toBeUndefined();
      const replay = await ownerGraphql(decisionMutation, { input });
      expect(replay.errors[0].extensions.code).toBe("FORBIDDEN");
    },
  );
});

test("S14 beyond deadline requires owner decision and commits the schedule atomically", async () => {
  await check(
    "beyond deadline owner escalation and forecast late acceptance",
    async () => {
      const title = `S14 late path ${run.runId}`;
      const id = await createScheduled(title, contributorId);
      await request(id, 30);
      await action(title, "assess");
      const workspace = await extensions();
      const row = workspace.requests.find(
        (r: { taskId: string }) => r.taskId === id,
      );
      const denied = await run.graphql(
        leader,
        decisionMutation,
        {
          input: {
            projectId: project.id,
            extensionId: row.id,
            assessmentId: row.assessmentId,
            projectVersion: workspace.project.version,
            version: row.version,
            requestId: crypto.randomUUID(),
            outcome: "APPROVE",
            reason: `Owned ${run.runId}`,
            selfConfirm: false,
            ownerPreviewId: null,
            confirm: true,
          },
        },
        run.primary,
      );
      expect(denied.errors[0].extensions.reason).toBe(
        "owner_deadline_decision_required",
      );
      await action(title, "decide", {
        owner: true,
        outcome: "ACCEPT_FORECAST_LATE",
      });
      const done = (await extensions()).requests.find(
        (r: { taskId: string }) => r.taskId === id,
      );
      expect(done.status).toBe("APPROVED");
      expect(done.decisionOutcome).toBe("ACCEPT_FORECAST_LATE");
    },
  );
});
test("S14 unknown impact stays pending and records follow up without inventing dates", async () => {
  await check(
    "unknown impact pending continuity and owner request for revised plan",
    async () => {
      const title = `S14 unknown path ${run.runId}`;
      const id = await createScheduled(title, contributorId, [], "2020-01-01");
      await request(id, 1);
      await action(title, "assess");
      const workspace = await extensions();
      const row = workspace.requests.find(
        (r: { taskId: string }) => r.taskId === id,
      );
      expect(row.status).toBe("PENDING");
      expect(row.assessmentState).toBe("UNASSESSED");
      expect(row.forecastAt).toBeNull();
      const denied = await run.graphql(
        leader,
        decisionMutation,
        {
          input: {
            projectId: project.id,
            extensionId: row.id,
            assessmentId: row.assessmentId,
            projectVersion: workspace.project.version,
            version: row.version,
            requestId: crypto.randomUUID(),
            outcome: "APPROVE",
            reason: `Owned ${run.runId}`,
            selfConfirm: false,
            ownerPreviewId: null,
            confirm: true,
          },
        },
        run.primary,
      );
      expect(denied.errors[0].extensions.reason).toBe(
        "extension_assessment_required",
      );
      await action(title, "decide", { owner: true, outcome: "REQUEST_REPLAN" });
      expect(
        (await extensions()).requests.find(
          (r: { taskId: string }) => r.taskId === id,
        ).status,
      ).toBe("REPLAN_REQUESTED");
    },
  );
});
test("S14 owner resolves a reassigned request without transferring its approval", async () => {
  await check(
    "reassigned request owner resolution and new assignee continuity",
    async () => {
      const title = `S14 reassigned request ${run.runId}`;
      const id = await createScheduled(title, contributorId);
      const old = await request(id, 1);
      const current = await state();
      const task = current.tasks.find((t: { id: string }) => t.id === id);
      const assigned = await run.graphql(
        leader,
        mutation,
        {
          input: {
            projectId: project.id,
            projectVersion: current.project.version,
            taskId: id,
            version: task.details.version,
            requestId: crypto.randomUUID(),
            action: "ASSIGN",
            title: null,
            instructions: null,
            acceptanceCriteria: null,
            assigneeId: leaderId,
            reason: `Owned S14 reassignment ${run.runId}`,
            confirm: true,
          },
        },
        run.primary,
      );
      expect(assigned.errors).toBeUndefined();
      await action(title, "assess", { owner: true });
      await action(title, "decide", { owner: true, outcome: "REQUEST_REPLAN" });
      const row = (await extensions()).requests.find(
        (r: { id: string }) => r.id === old.extensionId,
      );
      expect(row.status).toBe("REPLAN_REQUESTED");
      const schedule = await run.graphql(
        leader,
        "query($id:ID!){projectSchedule(id:$id){tasks{plan{id duration dueAt} original{dueAt}}}}",
        { id: project.id },
        run.primary,
      );
      expect(schedule.errors).toBeUndefined();
      const plan = schedule.data.projectSchedule.tasks.find(
        (t: { plan: { id: string } }) => t.plan.id === id,
      );
      expect(plan.plan.duration).toBe(1);
      expect(plan.plan.dueAt).toBe(plan.original.dueAt);
      const fresh = await request(id, 1, leader, run.primary);
      expect(fresh.extensionId).not.toBe(old.extensionId);
    },
  );
});

test("S14 peer privacy exact origin responsive layout and leader revocation remain enforced", async () => {
  await check(
    "privacy origin viewport and immediate leader revocation",
    async () => {
      const peers = await extensions(member, run.peer);
      expect(
        peers.requests.every(
          (r: {
            taskId: string;
            impact: string | null;
            forecastAt: string | null;
          }) =>
            r.taskId !== ownTask && r.impact === null && r.forecastAt === null,
        ),
      ).toBe(true);
      const rejected = await page.request.post("/projects/extension-command", {
        headers: { Origin: "https://unrelated.invalid" },
        data: { action: "assess", input: {} },
      });
      expect(rejected.status()).toBe(403);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
      const current = await state();
      const removed = await ownerGraphql(
        "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
        {
          input: {
            projectId: project.id,
            version: current.project.version,
            requestId: crypto.randomUUID(),
            accountId: leaderId,
            action: "remove",
            responsibility: "LEADER",
            duties: `Owned ${run.runId}`,
            confirm: true,
          },
        },
      );
      expect(removed.errors).toBeUndefined();
      const denied = await run.graphql(
        leader,
        extensionQuery,
        { id: project.id },
        run.primary,
      );
      expect(denied.errors[0].extensions.reason).toBe("project_not_found");
      const route = await page.goto(`/projects/${project.id}/extensions`);
      expect(route?.status()).toBe(404);
    },
  );
});
