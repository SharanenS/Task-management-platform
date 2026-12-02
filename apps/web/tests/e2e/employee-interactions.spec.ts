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
let ownTaskId: string;

let project: { id: string; version: number };
let leaderId: string;
let contributorId: string;
let calendarConfig: {
  timezone: string;
  week: { weekday: number; working: boolean }[];
  holidays: { date: string }[];
  exceptions: { date: string; working: boolean }[];
};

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
    run.diagnostic(error, test.info().project.name, stage);
    throw new Error(`S17 boundary failed: ${stage}`);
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
  run.diagnosticScope = "s17";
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
      const calendar = await run.graphql(
        leader,
        "{companyCalendar{current{config{timezone week{weekday working} holidays{date} exceptions{date working}}}}}",
      );
      expect(calendar.errors).toBeUndefined();
      calendarConfig = calendar.data.companyCalendar.current.config;
      run.boundary = "owned manager sign-in and project creation";
      run.checkpoint(test.info().project.name);
      await run.login(ownerPage, run.secondary);
      const preview = await ownerGraphql(
        "mutation($input:ProjectPreviewInput!){previewProject(input:$input){previewId}}",
        {
          input: {
            name: `Task breakdown ${run.runId}`,
            objectives: "Owned S17 acceptance",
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
            duties: `Owned S17 leader ${run.runId}`,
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

async function createTask(
  title: string,
  assigneeId: string,
  instructions: string,
  prerequisites: string[] = [],
  schedule?: { start: string; duration: number },
) {
  const current = await state();
  const value = await run.graphql(
    leader,
    mutation,
    {
      input: {
        projectId: project.id,
        projectVersion: current.project.version,
        taskId: null,
        version: 0,
        action: "CREATE",
        requestId: crypto.randomUUID(),
        title,
        instructions,
        acceptanceCriteria: `Owned S17 acceptance ${run.runId}`,
        assigneeId,
        reason: `Owned S17 planning ${run.runId}`,
        confirm: true,
      },
    },
    run.primary,
  );
  expect(value.errors).toBeUndefined();
  const task = value.data.changeTask;
  const preview = await run.graphql(
    leader,
    "mutation($input:PreviewTaskScheduleInput!){previewTaskSchedule(input:$input){previewId}}",
    {
      input: {
        projectId: project.id,
        taskId: task.taskId,
        projectVersion: task.projectVersion,
        version: task.version,
        requestedStart: schedule?.start ?? recentWorkday(),
        duration: schedule?.duration ?? 1,
        prerequisites,
        reason: `Owned S17 plan ${run.runId}`,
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

function recentWorkday() {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: calendarConfig.timezone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    })
      .formatToParts(new Date())
      .map((p) => [p.type, p.value]),
  );
  const date = new Date(`${parts.year}-${parts.month}-${parts.day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() - 14);
  for (let i = 0; i < 1000; i++) {
    date.setUTCDate(date.getUTCDate() - 1);
    const day = date.toISOString().slice(0, 10);
    const exception = calendarConfig.exceptions.find((e) => e.date === day);
    const working = exception
      ? exception.working
      : !calendarConfig.holidays.some((h) => h.date === day) &&
        calendarConfig.week.some(
          (w) => w.weekday === (date.getUTCDay() || 7) && w.working,
        );
    if (working) return day;
  }
  throw new Error("No recent working date in the approved calendar window");
}

async function coordinationCommitted(click: () => Promise<unknown>) {
  const saved = memberPage.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      url.origin === appOrigin &&
      url.pathname === "/employee/coordination-command" &&
      response.request().method() === "POST"
    );
  });
  await click();
  expect(
    (await saved).status(),
    "Coordination command must commit before reading its outcome",
  ).toBe(200);
}

let recordId: string;
const coordQuery =
  "query($id:ID!){myCoordination(id:$id,page:0){records{id dueAt recipients{accountId responseState response acknowledgement respondedAt}}}}";
const futureDay = () =>
  new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10);

test("S17 employee requests working days and tracks pending continuity", async () => {
  await check("employee extension request UI", async () => {
    ownTaskId = await createTask(
      `S17 private work ${run.runId}`,
      contributorId,
      "Private S17 instructions",
      [],
      { start: futureDay(), duration: 1 },
    );
    await memberPage.goto(
      `/employee/projects/${project.id}/extensions?task=${ownTaskId}`,
    );
    const form = memberPage.getByRole("group", {
      name: "Request additional working days",
      exact: true,
    });
    await form.getByLabel("Additional working days").fill("1");
    await form
      .getByLabel("Reason", { exact: true })
      .fill(`S17 extension ${run.runId}`);
    await form.getByRole("checkbox").check();
    await form
      .getByRole("button", {
        name: "Request additional working days",
        exact: true,
      })
      .click();
    await expect(
      memberPage.getByText(`S17 extension ${run.runId}`, { exact: true }),
    ).toBeVisible();
    await expect(
      memberPage.getByText(/PENDING.*1 additional working days/),
    ).toBeVisible();
    const current = await run.graphql(
      member,
      "query($p:ID!,$t:ID!){personalTask(projectId:$p,taskId:$t){task{originalDueAt dueAt status}}}",
      { p: project.id, t: ownTaskId },
      run.peer,
    );
    expect(current.errors).toBeUndefined();
    expect(current.data.personalTask.task.dueAt).toBe(
      current.data.personalTask.task.originalDueAt,
    );
    expect(current.data.personalTask.task.status).toBe("PENDING");
  });
});

test("S17 leader decision reaches the employee and portal notification feed", async () => {
  await check("leader extension approval and employee tracking", async () => {
    await page.goto(`/projects/${project.id}/extensions`);
    const article = page.getByRole("article").filter({
      has: page.getByRole("heading", {
        name: `S17 private work ${run.runId}`,
        exact: true,
      }),
    });
    const assess = article.getByRole("group", {
      name: "Assess extension impact",
      exact: true,
    });
    await assess
      .getByLabel("Assessment follow-up reason", { exact: true })
      .fill("Independent leader assessment");
    await assess.getByLabel("Affected team").fill("Project team");
    await assess.getByRole("checkbox").check();
    await assess
      .getByRole("button", { name: "Assess extension impact", exact: true })
      .click();
    const decision = article.getByRole("group", {
      name: "Record extension decision",
      exact: true,
    });
    await decision
      .getByLabel("Reason", { exact: true })
      .fill("Approved one additional working day");
    await decision.getByRole("checkbox").check();
    const savedDecision = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.origin === appOrigin &&
        url.pathname === "/projects/extension-command" &&
        response.request().method() === "POST"
      );
    });
    await decision
      .getByRole("button", { name: "Record extension decision", exact: true })
      .click();
    const receipt = await savedDecision;
    expect(
      receipt.status(),
      "Decision command must commit before tracking its outcome",
    ).toBe(200);
    await expect(
      article.getByText("Approved one additional working day", { exact: true }),
    ).toBeVisible();
    await memberPage.goto(`/employee/projects/${project.id}/extensions`);
    await expect(
      memberPage.getByText("Approved one additional working day", {
        exact: true,
      }),
    ).toBeVisible();
    await memberPage.goto(`/employee/projects/${project.id}/notifications`);
    await expect(
      memberPage.getByRole("link", {
        name: "An extension decision has been recorded",
        exact: true,
      }),
    ).toBeVisible();
  });
});

test("S17 manager update request is private and can be acknowledged separately", async () => {
  await check("current named recipient acknowledgement", async () => {
    const made = await ownerGraphql(
      "mutation($input:CreateCoordinationInput!){createCoordination(input:$input){id}}",
      {
        input: {
          projectId: project.id,
          requestId: crypto.randomUUID(),
          kind: "UPDATE",
          topic: `S17 update ${run.runId}`,
          details: "Please provide progress, blockers and next steps",
          dueAt: new Date(Date.now() + 86400000).toISOString(),
          location: "",
          acknowledgementRequired: true,
          recipients: [contributorId],
          confirm: true,
        },
      },
    );
    expect(made.errors).toBeUndefined();
    recordId = made.data.createCoordination.id;
    const peer = await run.graphql(
      leader,
      coordQuery,
      { id: project.id },
      run.primary,
    );
    expect(peer.errors).toBeUndefined();
    expect(peer.data.myCoordination.records).toEqual([]);
    await memberPage.goto(`/employee/projects/${project.id}/coordination`);
    const ack = memberPage.getByRole("group").filter({
      has: memberPage.getByRole("button", {
        name: "Acknowledge request",
        exact: true,
      }),
    });
    await ack.getByRole("checkbox").check();
    await coordinationCommitted(() => ack.getByRole("button").click());
    await expect(
      memberPage.getByText(/Acknowledgement: ACKNOWLEDGED.*Response: PENDING/),
    ).toBeVisible();
  });
});

test("S17 employee structured response is retained for the current manager", async () => {
  await check("structured response and manager read", async () => {
    const form = memberPage.getByRole("group", {
      name: "Respond to this request",
      exact: true,
    });
    await form
      .getByLabel("Progress update", { exact: true })
      .fill("Planning complete");
    await form.getByLabel("Blockers or none", { exact: true }).fill("None");
    await form
      .getByLabel("Next steps", { exact: true })
      .fill("Implement checks");
    await form.getByRole("checkbox").check();
    await coordinationCommitted(() =>
      form
        .getByRole("button", { name: "Submit response", exact: true })
        .click(),
    );
    await expect(
      memberPage.getByRole("heading", {
        name: "Your recorded response",
        exact: true,
      }),
    ).toBeVisible();
    await ownerPage.goto(`/manager/projects/${project.id}/coordination`);
    await expect(ownerPage.getByText(/Planning complete/)).toBeVisible();
    await expect(
      ownerPage.getByText(/UPDATE.*Required time is upcoming/),
    ).toBeVisible();
    const own = await run.graphql(
      member,
      coordQuery,
      { id: project.id },
      run.peer,
    );
    expect(own.data.myCoordination.records[0].recipients).toHaveLength(1);
    expect(own.data.myCoordination.records[0].recipients[0].responseState).toBe(
      "RESPONDED",
    );
    const feed = await run.graphql(
      member,
      "query($id:ID!){projectNotifications(id:$id,page:0){items{kind createdAt}}}",
      { id: project.id },
      run.peer,
    );
    expect(feed.errors).toBeUndefined();
    const notification = feed.data.projectNotifications.items.find(
      (item: { kind: string; createdAt: string }) =>
        item.kind === "COORDINATION_RESPONDED",
    );
    expect(notification.createdAt).toBe(
      own.data.myCoordination.records[0].recipients[0].respondedAt,
    );
  });
});

test("S17 meeting alternatives preserve the original scheduled time", async () => {
  await check("meeting alternative response", async () => {
    const dueAt = new Date(Date.now() + 2 * 86400000).toISOString();
    const made = await ownerGraphql(
      "mutation($input:CreateCoordinationInput!){createCoordination(input:$input){id dueAt}}",
      {
        input: {
          projectId: project.id,
          requestId: crypto.randomUUID(),
          kind: "MEETING",
          topic: `S17 meeting ${run.runId}`,
          details: "Internal review",
          dueAt,
          location: "Cabin 2",
          acknowledgementRequired: true,
          recipients: [contributorId],
          confirm: true,
        },
      },
    );
    expect(made.errors).toBeUndefined();
    await memberPage.goto(`/employee/projects/${project.id}/coordination`);
    const section = memberPage.getByRole("region").filter({
      has: memberPage.getByRole("heading", {
        name: `S17 meeting ${run.runId}`,
        exact: true,
      }),
    });
    await section
      .getByLabel("Meeting response", { exact: true })
      .selectOption("ALTERNATIVE");
    await section
      .getByLabel("Alternative time (your local time)", { exact: true })
      .fill(new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 16));
    await section
      .getByLabel("Reason for alternative", { exact: true })
      .fill("Another appointment");
    const form = section.getByRole("group").filter({
      has: memberPage.getByRole("button", {
        name: "Submit response",
        exact: true,
      }),
    });
    await form.getByRole("checkbox").check();
    await coordinationCommitted(() => form.getByRole("button").click());
    await expect(section.getByText(/Another appointment/)).toBeVisible();
    const own = await run.graphql(
      member,
      coordQuery,
      { id: project.id },
      run.peer,
    );
    expect(
      own.data.myCoordination.records.find(
        (r: { id: string }) => r.id === made.data.createCoordination.id,
      ).dueAt,
    ).toBe(made.data.createCoordination.dueAt);
  });
});

test("S17 exact origin and current recipient revocation deny further access", async () => {
  await check("origin and immediate membership revocation", async () => {
    const denied = await member.request.post(
      `${appOrigin}/employee/coordination-command`,
      { headers: { Origin: "https://foreign.invalid" }, data: {} },
    );
    expect(denied.status()).toBe(403);
    const membership = await ownerGraphql(
      "query($id:ID!){projectMembership(id:$id){project{version}}}",
      { id: project.id },
    );
    const revoked = await ownerGraphql(
      "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
      {
        input: {
          projectId: project.id,
          version: membership.data.projectMembership.project.version,
          requestId: crypto.randomUUID(),
          accountId: contributorId,
          action: "remove",
          responsibility: "CONTRIBUTOR",
          duties: "",
          confirm: true,
        },
      },
    );
    expect(revoked.errors).toBeUndefined();
    const result = await run.graphql(
      member,
      coordQuery,
      { id: project.id },
      run.peer,
    );
    expect(result.errors).toBeDefined();
    await memberPage.goto(`/employee/projects/${project.id}/coordination`);
    await expect(
      memberPage.getByRole("heading", {
        name: "This page isn’t available.",
        exact: true,
      }),
    ).toBeVisible();
    expect(await memberPage.content()).not.toContain(recordId);
  });
});
