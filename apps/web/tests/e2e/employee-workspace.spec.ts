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
let peerTaskId: string;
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
    run.diagnostic(error, test.info().project.name);
    throw new Error(`S15 boundary failed: ${run.boundary}`);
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
  run.diagnosticScope = "s15";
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
            objectives: "Owned S15 acceptance",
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
            duties: `Owned S15 leader ${run.runId}`,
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

const ownTitle = `S15 personal task ${run.runId}`;
const peerTitle = `S15 colleague task ${run.runId}`;
const privateOwn = `S15 own instructions ${run.runId}`;
const privatePeer = `S15 private colleague instructions ${run.runId}`;
const personalQuery =
  "query($id:ID!){personalWork(id:$id){project{id} hasMore hasMoreColleagues tasks{id instructions dueAt readiness} colleagues{id title assigneeName status}}}";
const detailQuery =
  "query($project:ID!,$task:ID!){personalTask(projectId:$project,taskId:$task){task{id instructions dueAt prerequisites{id title status}}}}";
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
        acceptanceCriteria: `Owned S15 acceptance ${run.runId}`,
        assigneeId,
        reason: `Owned S15 planning ${run.runId}`,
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
        requestedStart: schedule?.start ?? "2030-01-02",
        duration: schedule?.duration ?? 2,
        prerequisites,
        reason: `Owned S15 plan ${run.runId}`,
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

test("S15 employee landing assigned projects and honest personal empty state", async ({
  browser,
}) => {
  await check("employee entry and owned project visibility", async () => {
    const unauthenticated = await browser.newContext({ baseURL: appOrigin });
    try {
      const p = await unauthenticated.newPage();
      await p.goto("/employee");
      await expect(p).toHaveURL(new URL("/sign-in", appOrigin).href);
    } finally {
      await unauthenticated.close();
    }
    await memberPage.goto("/auth/ready");
    await expect(memberPage).toHaveURL(new URL("/employee", appOrigin).href);
    await expect(
      memberPage.getByRole("heading", { name: "My workspace", exact: true }),
    ).toBeVisible();
    await memberPage
      .getByRole("link", { name: `Task breakdown ${run.runId}`, exact: true })
      .click();
    await expect(
      memberPage.getByRole("heading", { name: "My tasks", exact: true }),
    ).toBeVisible();
    await expect(
      memberPage.getByText(
        "No tasks are currently assigned to you on this page.",
        { exact: true },
      ),
    ).toBeVisible();
  });
});

test("S15 own task detail schedule readiness and structurally public prerequisites", async () => {
  await check("own private work and colleague summary projection", async () => {
    peerTaskId = await createTask(peerTitle, leaderId, privatePeer);
    ownTaskId = await createTask(ownTitle, contributorId, privateOwn, [
      peerTaskId,
    ]);
    await memberPage.goto(`/employee/projects/${project.id}`);
    const summaries = memberPage.getByRole("region", {
      name: "Colleague task summaries",
      exact: true,
    });
    await expect(summaries.getByText(peerTitle, { exact: true })).toBeVisible();
    await expect(
      memberPage.getByText(privatePeer, { exact: true }),
    ).toHaveCount(0);
    await memberPage.getByRole("link", { name: ownTitle, exact: true }).click();
    await expect(
      memberPage.getByRole("heading", { name: ownTitle, exact: true }),
    ).toBeVisible();
    await expect(
      memberPage.getByText(privateOwn, { exact: true }),
    ).toBeVisible();
    await expect(
      memberPage.getByText("Waiting for prerequisites", { exact: true }),
    ).toBeVisible();
    await expect(
      memberPage.getByText(peerTitle, { exact: true }),
    ).toBeVisible();
    await expect(
      memberPage.getByText(privatePeer, { exact: true }),
    ).toHaveCount(0);
    const response = await run.graphql(
      member,
      personalQuery,
      { id: project.id },
      run.peer,
    );
    expect(response.errors).toBeUndefined();
    expect(
      response.data.personalWork.tasks.map((t: { id: string }) => t.id),
    ).toEqual([ownTaskId]);
    expect(
      Object.keys(response.data.personalWork.colleagues[0]).sort(),
    ).toEqual(["assigneeName", "id", "status", "title"]);
    expect(JSON.stringify(response)).not.toContain(privatePeer);
  });
});

function previousWorkingDate() {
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

test("S15 existing started work shows own progress without inferring completion", async () => {
  await check(
    "existing own execution projection and peer progress privacy",
    async () => {
      const id = await createTask(
        `S15 existing execution ${run.runId}`,
        leaderId,
        `Owned existing execution ${run.runId}`,
        [],
        { start: previousWorkingDate(), duration: 30 },
      );
      const command =
        "mutation($input:ExecuteTaskInput!){executeTask(input:$input){taskId version projectVersion}}";
      for (const action of ["START", "PROGRESS"]) {
        const current = await state();
        const task = current.tasks.find((t: { id: string }) => t.id === id);
        const result = await run.graphql(
          leader,
          command,
          {
            input: {
              projectId: project.id,
              taskId: id,
              projectVersion: current.project.version,
              version: task.details.version,
              requestId: crypto.randomUUID(),
              action,
              note: `Owned S15 existing work ${run.runId}`,
              progress: action === "START" ? 0 : 35,
              blocker:
                action === "START" ? null : `Private S15 blocker ${run.runId}`,
              confirm: true,
            },
          },
          run.primary,
        );
        expect(result.errors).toBeUndefined();
      }
      await page.goto(`/employee/projects/${project.id}/tasks/${id}`);
      await expect(page.getByText("35%", { exact: true })).toBeVisible();
      await expect(
        page
          .locator("section")
          .filter({
            has: page.getByRole("heading", {
              name: "Task details",
              exact: true,
            }),
          })
          .getByText(`Private S15 blocker ${run.runId}`, { exact: true }),
      ).toBeVisible();
      const detail = await run.graphql(
        leader,
        "query($project:ID!,$task:ID!){personalTask(projectId:$project,taskId:$task){task{status progress completedAt}}}",
        { project: project.id, task: id },
        run.primary,
      );
      expect(detail.errors).toBeUndefined();
      expect(detail.data.personalTask.task.status).toBe("IN_PROGRESS");
      expect(detail.data.personalTask.task.completedAt).toBeNull();
      const peer = await run.graphql(
        member,
        personalQuery,
        { id: project.id },
        run.peer,
      );
      expect(peer.errors).toBeUndefined();
      expect(JSON.stringify(peer)).not.toContain(
        `Private S15 blocker ${run.runId}`,
      );
    },
  );
});

test("S15 direct queries reject peer details private filters unrelated projects and changed roles", async () => {
  await check("API nested privacy and current employee authority", async () => {
    const peerDetail = await run.graphql(
      member,
      detailQuery,
      { project: project.id, task: peerTaskId },
      run.peer,
    );
    expect(peerDetail.errors[0].extensions.reason).toBe(
      "personal_task_not_found",
    );
    const privateSelection = await run.graphql(
      member,
      "query($id:ID!){personalWork(id:$id){colleagues{instructions dueAt progress}}}",
      { id: project.id },
      run.peer,
    );
    expect(privateSelection.errors.length).toBeGreaterThan(0);
    expect(privateSelection.data).toBeNull();
    const privateSort = await run.graphql(
      member,
      'query($id:ID!){personalWork(id:$id,sort:"dueAt"){hasMore}}',
      { id: project.id },
      run.peer,
    );
    expect(privateSort.errors.length).toBeGreaterThan(0);
    expect(privateSort.data).toBeNull();
    const unknown = await run.graphql(
      member,
      personalQuery,
      { id: crypto.randomUUID() },
      run.peer,
    );
    expect(unknown.errors[0].extensions.reason).toBe("project_not_found");
    const peerPage = await member.request.get(
      `/employee/projects/${project.id}/tasks/${peerTaskId}`,
    );
    expect(peerPage.status()).toBe(404);
    expect(await peerPage.text()).not.toContain(privatePeer);
    run.people("role", "HR");
    try {
      const revoked = await run.graphql(
        leader,
        personalQuery,
        { id: project.id },
        run.primary,
      );
      expect(revoked.errors[0].extensions.code).toBe("FORBIDDEN");
      await page.goto("/employee");
      await expect(page).toHaveURL(new URL("/access-denied", appOrigin).href);
    } finally {
      run.people("role", "EMPLOYEE");
    }
  });
});

test("S15 reassignment and membership revocation immediately remove personal access", async () => {
  await check(
    "same session reassignment and membership revocation",
    async () => {
      const current = await state();
      const task = current.tasks.find(
        (t: { id: string }) => t.id === ownTaskId,
      );
      const changed = await run.graphql(
        leader,
        mutation,
        {
          input: {
            projectId: project.id,
            projectVersion: current.project.version,
            taskId: ownTaskId,
            version: task.details.version,
            requestId: crypto.randomUUID(),
            action: "ASSIGN",
            title: null,
            instructions: null,
            acceptanceCriteria: null,
            assigneeId: leaderId,
            reason: `Owned S15 reassignment ${run.runId}`,
            confirm: true,
          },
        },
        run.primary,
      );
      expect(changed.errors).toBeUndefined();
      const denied = await run.graphql(
        member,
        detailQuery,
        { project: project.id, task: ownTaskId },
        run.peer,
      );
      expect(denied.errors[0].extensions.reason).toBe(
        "personal_task_not_found",
      );
      await memberPage.reload();
      await expect(
        memberPage.getByText(privateOwn, { exact: true }),
      ).toHaveCount(0);
      const after = await state();
      const removed = await ownerGraphql(
        "mutation($input:ChangeProjectMembershipInput!){changeProjectMembership(input:$input){version}}",
        {
          input: {
            projectId: project.id,
            version: after.project.version,
            requestId: crypto.randomUUID(),
            accountId: contributorId,
            action: "remove",
            responsibility: "CONTRIBUTOR",
            duties: `Owned S15 removal ${run.runId}`,
            confirm: true,
          },
        },
      );
      expect(removed.errors).toBeUndefined();
      const deniedProject = await run.graphql(
        member,
        personalQuery,
        { id: project.id },
        run.peer,
      );
      expect(deniedProject.errors[0].extensions.reason).toBe(
        "project_not_found",
      );
      await memberPage.goto(`/employee/projects/${project.id}`);
      await expect(
        memberPage.getByText(privateOwn, { exact: true }),
      ).toHaveCount(0);
      await memberPage.goto("/employee/projects");
      await expect(
        memberPage.getByRole("link", {
          name: `Task breakdown ${run.runId}`,
          exact: true,
        }),
      ).toHaveCount(0);
    },
  );
});

test("S15 responsive employee navigation keyboard entry and secure logout", async () => {
  await check("employee responsive keyboard and logout", async () => {
    await memberPage.goto("/employee");
    await expect(
      memberPage.getByRole("heading", { name: "My workspace", exact: true }),
    ).toBeVisible();
    await memberPage.keyboard.press("Tab");
    await expect(
      memberPage.getByRole("link", {
        name: "Skip to main content",
        exact: true,
      }),
    ).toBeFocused();
    await memberPage.keyboard.press("Enter");
    await memberPage.evaluate(() => {
      const name = document.querySelector(".employee-body > header strong");
      if (!name) throw new Error("Employee account label is missing");
      name.textContent = "L".repeat(150);
    });
    expect(
      await memberPage.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    await memberPage
      .getByRole("navigation", { name: "Employee workspace", exact: true })
      .getByRole("link", { name: "Assigned projects", exact: true })
      .click();
    await expect(memberPage).toHaveURL(
      new URL("/employee/projects", appOrigin).href,
    );
    await memberPage
      .getByRole("button", { name: "Sign out", exact: true })
      .click();
    await expect(
      memberPage.getByRole("heading", {
        name: "See you next time.",
        exact: true,
      }),
    ).toBeVisible();
    expect(
      (await member.cookies(appOrigin)).some(
        (c) => c.name === "taskspace_session",
      ),
    ).toBe(false);
  });
});
