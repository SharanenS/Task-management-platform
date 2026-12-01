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
let childTaskId: string;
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
    throw new Error(`S16 boundary failed: ${stage}`);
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
  run.diagnosticScope = "s16";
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
            objectives: "Owned S16 acceptance",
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
            duties: `Owned S16 leader ${run.runId}`,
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
        acceptanceCriteria: `Owned S16 acceptance ${run.runId}`,
        assigneeId,
        reason: `Owned S16 planning ${run.runId}`,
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
        reason: `Owned S16 plan ${run.runId}`,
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

const title = `S16 assigned work ${run.runId}`;
const detailQuery =
  "query($p:ID!,$t:ID!){personalTask(projectId:$p,taskId:$t){version canAct project{id version} task{id status progress blocker originalDueAt dueAt} workHistory{id action note} submissions{id summary pending decision{feedback outcome}}}}";
let originalDue: string;
async function detail(id = ownTaskId) {
  const result = await run.graphql(
    member,
    detailQuery,
    { p: project.id, t: id },
    run.peer,
  );
  expect(result.errors).toBeUndefined();
  return result.data.personalTask;
}
async function actOnPage(
  action: string,
  note: string,
  progress?: string,
  blocker?: string,
) {
  const form = memberPage.getByRole("group", { name: action, exact: true });
  await form
    .getByLabel(
      action === "Submit completion for review"
        ? "Completion summary"
        : "Work note",
      { exact: true },
    )
    .fill(note);
  if (progress !== undefined)
    await form.getByLabel("Progress percent", { exact: true }).fill(progress);
  if (blocker !== undefined)
    await form.getByLabel("Current blocker", { exact: true }).fill(blocker);
  await form.getByRole("checkbox").check();
  const response = memberPage.waitForResponse(
    (r) =>
      new URL(r.url()).origin === appOrigin &&
      new URL(r.url()).pathname === "/projects/review-command" &&
      r.request().method() === "POST",
  );
  await form.getByRole("button", { name: action, exact: true }).click();
  const result = await response;
  expect(result.status()).toBe(200);
  return result.request().postDataJSON();
}
async function review(outcome: "RETURN" | "APPROVE", feedback: string) {
  await page.goto(`/projects/${project.id}/reviews`);
  const card = page
    .getByRole("article")
    .filter({ has: page.getByRole("heading", { name: title, exact: true }) });
  const form = card.getByRole("group", {
    name: "Record review decision",
    exact: true,
  });
  await form.getByLabel("Decision", { exact: true }).selectOption(outcome);
  await form.getByLabel("Review feedback", { exact: true }).fill(feedback);
  await form.getByRole("checkbox").check();
  const response = page.waitForResponse(
    (r) =>
      new URL(r.url()).origin === appOrigin &&
      new URL(r.url()).pathname === "/projects/review-command" &&
      r.request().method() === "POST",
  );
  const load = page.waitForEvent("load");
  await form
    .getByRole("button", { name: "Record review decision", exact: true })
    .click();
  expect((await response).status()).toBe(200);
  await load;
}

test("S16 assignee starts eligible work records progress and safely replays without completing", async () => {
  await check(
    "employee UI start progress confirmation replay and dependency gate",
    async () => {
      ownTaskId = await createTask(
        title,
        contributorId,
        `S16 private instructions ${run.runId}`,
      );
      childTaskId = await createTask(
        `S16 dependent ${run.runId}`,
        contributorId,
        "Owned dependent instructions",
        [ownTaskId],
      );
      await memberPage.goto(
        `/employee/projects/${project.id}/tasks/${childTaskId}`,
      );
      await expect(
        memberPage.getByRole("button", { name: "Start my task", exact: true }),
      ).toHaveCount(0);
      await memberPage.goto(
        `/employee/projects/${project.id}/tasks/${ownTaskId}`,
      );
      originalDue = (await detail()).task.originalDueAt;
      const first = await actOnPage(
        "Start my task",
        "Started my assigned work",
      );
      await expect(
        memberPage.getByRole("group", {
          name: "Save my progress",
          exact: true,
        }),
      ).toBeVisible();
      const replay = await member.request.post("/projects/review-command", {
        headers: { Origin: appOrigin },
        data: first,
      });
      expect(replay.status()).toBe(200);
      expect(
        (await detail()).workHistory.filter(
          (r: { action: string }) => r.action === "START",
        ),
      ).toHaveLength(1);
      const stale = await member.request.post("/projects/review-command", {
        headers: { Origin: appOrigin },
        data: {
          action: "execute",
          input: {
            ...first.input,
            action: "PROGRESS",
            version: 0,
            requestId: crypto.randomUUID(),
            note: "Rejected stale update",
            progress: 1,
          },
        },
      });
      expect(stale.status()).toBe(409);
      await actOnPage(
        "Save my progress",
        "Work reported",
        "35",
        "Waiting for acceptance evidence",
      );
      await expect(memberPage.getByText("35%", { exact: true })).toBeVisible();
      await expect(
        memberPage.getByRole("heading", {
          name: "Your recorded blocker",
          exact: true,
        }),
      ).toBeVisible();
      await actOnPage("Save my progress", "Blocker resolved", "100", "");
      await expect(memberPage.getByText("100%", { exact: true })).toBeVisible();
      await expect(
        memberPage.getByRole("heading", {
          name: "Your recorded blocker",
          exact: true,
        }),
      ).toHaveCount(0);
      expect((await detail()).task.status).toBe("IN_PROGRESS");
      expect(
        await memberPage.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    },
  );
});

test("S16 employee submission awaits independent review and returned feedback is retained", async () => {
  await check(
    "employee submission ordinary self-review denial and leader return",
    async () => {
      await actOnPage(
        "Submit completion for review",
        "Initial completion evidence",
      );
      await expect(
        memberPage.getByText(
          "Your completion submission is awaiting review. Work remains unapproved until a review decision is recorded.",
          { exact: true },
        ),
      ).toBeVisible();
      const current = await detail();
      expect(current.canAct).toBe(false);
      const denied = await run.graphql(
        member,
        "mutation($input:ReviewCompletionInput!){reviewCompletion(input:$input){taskId}}",
        {
          input: {
            projectId: project.id,
            taskId: ownTaskId,
            projectVersion: current.project.version,
            version: current.version,
            submissionId: current.submissions[0].id,
            requestId: crypto.randomUUID(),
            outcome: "APPROVE",
            feedback: "Forbidden own approval",
            selfConfirm: true,
            confirm: true,
          },
        },
        run.peer,
      );
      expect(denied.errors[0].extensions.code).toBe("FORBIDDEN");
      await expect(
        memberPage.getByRole("button", { name: /approve/i }),
      ).toHaveCount(0);
      await review("RETURN", "Please supply the missing acceptance evidence");
      await memberPage.reload();
      await expect(
        memberPage.getByText("Please supply the missing acceptance evidence", {
          exact: true,
        }),
      ).toBeVisible();
      await expect(
        memberPage.getByRole("group", {
          name: "Submit completion for review",
          exact: true,
        }),
      ).toBeVisible();
    },
  );
});

test("S16 resubmission reaches leader approval and unlocks dependent work without moving dates", async () => {
  await check(
    "resubmission retained feedback independent approval and dependency release",
    async () => {
      await actOnPage(
        "Submit completion for review",
        "Corrected completion evidence",
      );
      await expect(
        memberPage.getByText(
          "Your completion submission is awaiting review. Work remains unapproved until a review decision is recorded.",
          { exact: true },
        ),
      ).toBeVisible();
      await review("APPROVE", "Acceptance evidence independently verified");
      await memberPage.reload();
      await expect(
        memberPage.getByText(
          "Completion has been approved. Your recorded progress and planned dates remain separate from that decision.",
          { exact: true },
        ),
      ).toBeVisible();
      await expect(
        memberPage.getByText("Please supply the missing acceptance evidence", {
          exact: true,
        }),
      ).toBeVisible();
      await expect(
        memberPage.getByText("Acceptance evidence independently verified", {
          exact: true,
        }),
      ).toBeVisible();
      const current = await detail();
      expect(current.task.status).toBe("COMPLETED");
      expect(current.submissions).toHaveLength(2);
      expect(current.task.originalDueAt).toBe(originalDue);
      expect(current.task.dueAt).toBe(originalDue);
      await expect(
        memberPage.getByRole("button", {
          name: "Save my progress",
          exact: true,
        }),
      ).toHaveCount(0);
      await memberPage.goto(
        `/employee/projects/${project.id}/tasks/${childTaskId}`,
      );
      await expect(
        memberPage.getByRole("button", { name: "Start my task", exact: true }),
      ).toBeVisible();
      await actOnPage("Start my task", "Dependent work starts after approval");
      await expect(
        memberPage.getByRole("group", {
          name: "Save my progress",
          exact: true,
        }),
      ).toBeVisible();
    },
  );
});

test("S16 peer privacy origin rejection and membership revocation deny execution immediately", async () => {
  await check(
    "private peer execution data exact origin and current membership",
    async () => {
      const peerTask = await createTask(
        `S16 peer ${run.runId}`,
        leaderId,
        `S16 PEER PRIVATE ${run.runId}`,
      );
      const denied = await run.graphql(
        member,
        detailQuery,
        { p: project.id, t: peerTask },
        run.peer,
      );
      expect(denied.errors[0].extensions.reason).toBe(
        "personal_task_not_found",
      );
      const invalid = await run.graphql(
        member,
        "query($id:ID!){personalWork(id:$id){colleagues{workHistory{note}}}}",
        { id: project.id },
        run.peer,
      );
      expect(invalid.data).toBeNull();
      expect(invalid.errors.length).toBeGreaterThan(0);
      const current = await detail(childTaskId);
      const input = {
        projectId: project.id,
        taskId: childTaskId,
        projectVersion: current.project.version,
        version: current.version,
        requestId: crypto.randomUUID(),
        action: "PROGRESS",
        note: "Must not be recorded after revocation",
        progress: 25,
        blocker: null,
        confirm: true,
      };
      expect(
        (
          await member.request.post("/projects/review-command", {
            headers: { Origin: "https://untrusted.invalid" },
            data: { action: "execute", input },
          })
        ).status(),
      ).toBe(403);
      const removed = await ownerGraphql(
        "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
        {
          input: {
            projectId: project.id,
            version: current.project.version,
            requestId: crypto.randomUUID(),
            action: "remove",
            accountId: contributorId,
            responsibility: "CONTRIBUTOR",
            duties: "Owned S16 revocation",
            confirm: true,
          },
        },
      );
      expect(removed.errors).toBeUndefined();
      expect(
        (
          await member.request.post("/projects/review-command", {
            headers: { Origin: appOrigin },
            data: { action: "execute", input },
          })
        ).status(),
      ).toBe(409);
      const after = await run.graphql(
        member,
        detailQuery,
        { p: project.id, t: childTaskId },
        run.peer,
      );
      expect(after.errors[0].extensions.reason).toBe("project_not_found");
      await memberPage.reload();
      await expect(
        memberPage.getByRole("heading", {
          name: "This page isn’t available.",
          exact: true,
        }),
      ).toBeVisible();
      await expect(
        memberPage.getByText("Owned dependent instructions", { exact: true }),
      ).toHaveCount(0);
    },
  );
});
