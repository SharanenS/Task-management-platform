import {
  test,
  expect,
  type BrowserContext,
  type Page,
  type Locator,
} from "@playwright/test";
import {
  ProjectAcceptance,
  registerProjectCleanup,
} from "./project-acceptance-support";

test.describe.configure({ mode: "serial" });
const run = new ProjectAcceptance();
run.diagnosticScope = "s18";
run.requiresOrganizationCleanup = true;
let context: BrowserContext | undefined;
let secondary: BrowserContext | undefined;
let page: Page;
let person: { id: string; version: number };
let department: string;
let reportingManager: string;
const mutation =
  "mutation($input:HrEmploymentInput!){changeHrEmployment(input:$input){entityId state}}";
const workspace =
  "{hrWorkspace{employees{id displayName active version departmentName jobTitleName managerName} history{action entityName}}}";
async function check(stage: string, work: () => Promise<void>) {
  run.boundary = stage;
  run.checkpoint(test.info().project.name);
  try {
    await work();
  } catch (error) {
    run.diagnostic(error, test.info().project.name);
    try {
      if (page && !page.isClosed()) {
        const url = new URL(page.url());
        const appRoutes = [
          "/hr",
          "/auth/ready",
          "/sign-in",
          "/session-unavailable",
          "/session-expired",
          "/access-denied",
          "/hr/employees",
          "/hr/organization",
          "/auth/callback",
        ];
        const location =
          url.origin === "http://127.0.0.1:3020"
            ? appRoutes.includes(url.pathname)
              ? url.pathname
              : "other application route"
            : url.origin === "http://127.0.0.1:8180"
              ? "configured identity provider"
              : "other origin";
        const hasSession = (
          await page.context().cookies("http://127.0.0.1:3020")
        ).some((c) => c.name === "taskspace_session");
        run.diagnostic(
          new Error(
            `Safe page outcome: ${location}; application session cookie present: ${hasSession}`,
          ),
          test.info().project.name,
        );
      }
    } catch {
      /* The original failure is already retained if teardown closed the page. */
    }
    throw new Error(`S18 boundary failed: ${run.boundary}`);
  }
}
function checkpoint(stage: string) {
  run.boundary = stage;
  run.checkpoint(test.info().project.name);
}
async function save(form: Locator, button: string) {
  checkpoint(`${button}: confirmation`);
  await form
    .getByRole("checkbox", { name: "I confirm this employment change." })
    .check();
  checkpoint(`${button}: submission`);
  const response = page.waitForResponse((r) => {
    const url = new URL(r.url());
    return (
      url.origin === "http://127.0.0.1:3020" &&
      url.pathname === "/hr/employment-command" &&
      r.request().method() === "POST"
    );
  });
  await form.getByRole("button", { name: button, exact: true }).click();
  checkpoint(`${button}: command response`);
  expect((await response).status()).toBe(200);
  checkpoint(`${button}: accepted`);
}
async function responsive() {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await expect(page.getByRole("main")).toBeVisible();
}
test.beforeAll(async () => {
  await check("owned HR and manager fixture setup", async () => {
    await run.setup();
    run.people("role", "HR");
  });
});
test.beforeAll(async ({ browser }) => {
  await check("HR browser sign-in", async () => {
    context = await browser.newContext({
      baseURL: "http://127.0.0.1:3020",
      viewport: test.info().project.use.viewport,
    });
    page = await context.newPage();
    await run.login(page);
    await expect(page).toHaveURL("http://127.0.0.1:3020/hr");
  });
});
registerProjectCleanup(run, () => [
  [context, run.primary],
  [secondary, run.secondary],
]);

test("S18 HR creates directory-first employment records through confirmed responsive forms", async () => {
  await check("HR structure and directory creation", async () => {
    await expect(
      page.getByRole("heading", { name: "People workspace", exact: true }),
    ).toBeVisible();
    await page.goto("/hr/organization");
    let form = page.locator("form").filter({
      has: page.getByRole("button", {
        name: "Create department",
        exact: true,
      }),
    });
    await form
      .getByLabel("Name", { exact: true })
      .fill(`Department ${run.runId}`);
    await save(form, "Create department");
    await page.reload();
    await expect(
      page.getByRole("textbox", { name: "Name", exact: true }).first(),
    ).toBeVisible();
    const units = await run.graphql(
      context!,
      "{hrWorkspace{departments{id name} jobTitles{id name}}}",
    );
    expect(units.errors).toBeUndefined();
    department = units.data.hrWorkspace.departments.find(
      (u: { name: string }) => u.name.includes(run.runId),
    ).id;
    form = page.locator("form").filter({
      has: page.getByRole("button", {
        name: "Create job title",
        exact: true,
      }),
    });
    await form.getByLabel("Name", { exact: true }).fill(`Title ${run.runId}`);
    await save(form, "Create job title");
    const manager = await run.graphql(context!, mutation, {
      input: {
        requestId: crypto.randomUUID(),
        confirm: true,
        action: "EMPLOYEE_CREATE",
        name: `Reporting manager ${run.runId}`,
      },
    });
    expect(manager.errors).toBeUndefined();
    reportingManager = manager.data.changeHrEmployment.entityId;
    await page.goto("/hr/employees");
    form = page.locator("form").filter({
      has: page.getByRole("button", {
        name: "Create employee record",
        exact: true,
      }),
    });
    await form
      .getByLabel("Full name", { exact: true })
      .fill(`Employee ${run.runId}`);
    await form
      .getByLabel("Department", { exact: true })
      .selectOption(department);
    await form
      .getByLabel("Job title", { exact: true })
      .selectOption({ label: `Title ${run.runId}` });
    await form
      .getByLabel("Reports to", { exact: true })
      .selectOption(reportingManager);
    await save(form, "Create employee record");
    await expect(page).toHaveURL(/\/hr\/employees\/[a-f0-9-]+$/);
    await expect(
      page.getByRole("heading", { name: `Employee ${run.runId}`, exact: true }),
    ).toBeVisible();
    const value = await run.graphql(context!, workspace);
    expect(value.errors).toBeUndefined();
    person = value.data.hrWorkspace.employees.find(
      (e: { displayName: string }) => e.displayName === `Employee ${run.runId}`,
    );
    expect((person as { managerName?: string }).managerName).toBe(
      `Reporting manager ${run.runId}`,
    );
    expect(Object.keys(person).sort()).toEqual(
      [
        "id",
        "displayName",
        "active",
        "version",
        "departmentName",
        "jobTitleName",
        "managerName",
      ].sort(),
    );
    expect(
      run
        .people("organization_inspect")
        .employees.find((e: { id: string }) => e.id === person.id).accountId,
    ).toBeNull();
    await responsive();
  });
});

test("S18 HR edits basic reporting details with replay, version and reference protection", async () => {
  await check("basic employment update and shared validation", async () => {
    await page.goto(`/hr/employees/${person.id}`);
    const form = page.locator("form").filter({
      has: page.getByRole("button", {
        name: "Save employment details",
        exact: true,
      }),
    });
    await form
      .getByLabel("Full name", { exact: true })
      .fill(`Updated ${run.runId}`);
    await save(form, "Save employment details");
    await expect(
      page.getByRole("heading", { name: `Updated ${run.runId}`, exact: true }),
    ).toBeVisible();
    const current = await run.graphql(
      context!,
      "query($id:ID!){hrEmployee(id:$id){id displayName version}}",
      { id: person.id },
    );
    expect(current.errors).toBeUndefined();
    const stale = await run.graphql(context!, mutation, {
      input: {
        requestId: crypto.randomUUID(),
        confirm: true,
        action: "EMPLOYEE_UPDATE",
        entityId: person.id,
        version: person.version,
        name: `Stale ${run.runId}`,
      },
    });
    expect(stale.errors?.[0].extensions.code).toBe("HR_REJECTED");
    const input = {
      requestId: crypto.randomUUID(),
      confirm: true,
      action: "EMPLOYEE_UPDATE",
      entityId: person.id,
      version: current.data.hrEmployee.version,
      name: `Updated ${run.runId}`,
      departmentId: department,
      managerId: reportingManager,
    };
    const first = await run.graphql(context!, mutation, { input });
    expect(first.errors).toBeUndefined();
    const replay = await run.graphql(context!, mutation, { input });
    expect(replay.data).toEqual(first.data);
    const cycle = await run.graphql(context!, mutation, {
      input: {
        ...input,
        requestId: crypto.randomUUID(),
        version: current.data.hrEmployee.version + 1,
        managerId: person.id,
      },
    });
    expect(cycle.errors?.[0].extensions.code).toBe("HR_REJECTED");
    const units = await run.graphql(
      context!,
      "{hrWorkspace{departments{id version}}}",
    );
    const unit = units.data.hrWorkspace.departments.find(
      (u: { id: string }) => u.id === department,
    );
    const archive = await run.graphql(context!, mutation, {
      input: {
        requestId: crypto.randomUUID(),
        confirm: true,
        action: "UNIT_UPDATE",
        kind: "DEPARTMENT",
        entityId: department,
        version: unit.version,
        name: `Department ${run.runId}`,
        active: false,
      },
    });
    expect(archive.errors?.[0].extensions.code).toBe("HR_REJECTED");
    await page.goto("/hr/profile");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await responsive();
  });
});

test("S18 HR has no account privileges or project authority and rejects cross-origin commands", async ({
  browser,
}) => {
  await check("HR least privilege and manager separation", async () => {
    for (const query of [
      "{accountAdministration{accounts{id}}}",
      "{organizationWorkspace{employees{id}}}",
      "{projectWorkspace{projects{id}}}",
      "{companyCalendar{current{id}}}",
    ]) {
      const denied = await run.graphql(context!, query);
      expect(denied.errors?.[0].extensions.code).toBe("FORBIDDEN");
    }
    for (const field of [
      "accountId",
      "email",
      "roles",
      "subject",
      "password",
    ]) {
      const denied = await run.graphql(
        context!,
        `{hrWorkspace{employees{${field}}}}`,
      );
      expect(Boolean(denied.errors?.length)).toBe(true);
    }
    for (const path of ["/admin/accounts", "/manager/projects", "/projects"]) {
      await page.goto(path);
      await expect(page).toHaveURL("http://127.0.0.1:3020/access-denied");
    }
    const cross = await context!.request.post(
      "http://127.0.0.1:3020/hr/employment-command",
      {
        headers: { Origin: "https://untrusted.example" },
        data: {
          confirm: true,
          input: {
            action: "EMPLOYEE_CREATE",
            name: `Rejected ${run.runId}`,
            requestId: crypto.randomUUID(),
          },
        },
      },
    );
    expect(cross.status()).toBe(403);
    secondary = await browser.newContext({ baseURL: "http://127.0.0.1:3020" });
    const other = await secondary.newPage();
    await run.login(other, run.secondary);
    await expect(other).toHaveURL(/\/manager$/);
    const denied = await run.graphql(secondary, workspace, {}, run.secondary);
    expect(denied.errors?.[0].extensions.code).toBe("FORBIDDEN");
    await other.goto("/hr/employees");
    await expect(other).toHaveURL("http://127.0.0.1:3020/access-denied");
  });
});

test("S18 current HR role revocation removes read and write access without changing the session", async () => {
  await check("immediate HR role revocation", async () => {
    const before = (await context!.cookies("http://127.0.0.1:3020")).find(
      (c) => c.name === "taskspace_session",
    )!.value;
    run.people("role", "EMPLOYEE");
    const denied = await run.graphql(context!, workspace);
    expect(denied.errors?.[0].extensions.code).toBe("FORBIDDEN");
    const write = await run.graphql(context!, mutation, {
      input: {
        requestId: crypto.randomUUID(),
        confirm: true,
        action: "EMPLOYEE_CREATE",
        name: `Denied ${run.runId}`,
      },
    });
    expect(write.errors?.[0].extensions.code).toBe("FORBIDDEN");
    await page.goto("/hr/employees");
    await expect(page).toHaveURL("http://127.0.0.1:3020/access-denied");
    expect(
      (await context!.cookies("http://127.0.0.1:3020")).find(
        (c) => c.name === "taskspace_session",
      )!.value === before,
    ).toBe(true);
    expect(
      run
        .people("organization_inspect")
        .employees.some((e: { name: string }) => e.name.startsWith("Denied")),
    ).toBe(false);
  });
});
