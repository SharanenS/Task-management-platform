import {
  test,
  expect,
  type BrowserContext,
  type Page,
  type Locator,
} from "@playwright/test";
import {
  appOrigin,
  ProjectAcceptance,
  registerProjectCleanup,
} from "./project-acceptance-support";
test.describe.configure({ mode: "serial" });
const run = new ProjectAcceptance();
run.diagnosticScope = "s19";
run.requiresOrganizationCleanup = true;
run.requiresLifecycleCleanup = true;
let context: BrowserContext | undefined,
  manager: BrowserContext | undefined,
  peer: BrowserContext | undefined,
  page: Page,
  managerPage: Page;
let person: { id: string; version: number },
  peerPerson: { id: string; version: number },
  onboarding: { id: string; version: number },
  department: string;
let project: {
  id: string;
  version: number;
  ownerId: string;
  creatorId: string;
  approvedDeadline: string;
};
const reason = () => `S19 employment ${run.runId}`;
const cases =
  "{employmentLifecycle{cases{id employeeId employeeName employeeVersion kind state accessState version history{id action note}}}}";
const command =
  "mutation($input:EmploymentCommand!){changeEmploymentLifecycle(input:$input){entityId state accessState version}}";
const basic =
  "mutation($input:HrEmploymentInput!){changeHrEmployment(input:$input){entityId state}}";
async function check(stage: string, work: () => Promise<void>) {
  run.boundary = stage;
  run.checkpoint(test.info().project.name);
  try {
    await work();
  } catch (error) {
    run.diagnostic(error, test.info().project.name, stage);
    throw Error(`S19 boundary failed: ${stage}`);
  }
}
async function graphql(query: string, variables: Record<string, unknown> = {}) {
  return run.graphql(context!, query, variables);
}
async function change(action: string, fields: Record<string, unknown> = {}) {
  const result = await graphql(command, {
    input: {
      requestId: crypto.randomUUID(),
      action,
      reason: reason(),
      confirm: true,
      ...fields,
    },
  });
  expect(result.errors).toBeUndefined();
  return result.data.changeEmploymentLifecycle;
}
async function row(id: string) {
  const result = await graphql(cases);
  expect(result.errors).toBeUndefined();
  const found = result.data.employmentLifecycle.cases.find(
    (r: { id: string }) => r.id === id,
  );
  expect(Boolean(found)).toBe(true);
  return found;
}
async function role(value: "HR" | "ADMIN") {
  run.people("role", value);
  await page.goto(value === "HR" ? "/hr/lifecycle" : "/admin/lifecycle");
  await expect(
    page.getByRole("heading", { name: "Employment lifecycle", exact: true }),
  ).toBeVisible();
}
async function submit(form: Locator, label: string) {
  await form.getByLabel("Reason or handover note").fill(reason());
  await form
    .getByRole("checkbox", { name: "I confirm this employment change." })
    .check();
  const pending = page.waitForResponse((r) => {
    const u = new URL(r.url());
    return (
      u.origin === appOrigin &&
      u.pathname === "/employment-command" &&
      r.request().method() === "POST"
    );
  });
  await form.getByRole("button", { name: label, exact: true }).click();
  expect((await pending).status()).toBe(200);
}
async function responsive(target: Page = page) {
  expect(
    await target.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await expect(target.getByRole("main")).toBeVisible();
}
test.beforeAll(async () => {
  await check("owned HR manager and employee setup", async () => {
    await run.setup(true);
  });
});
test.beforeAll(async ({ browser }) => {
  await check("owned sessions and project baseline", async () => {
    context = await browser.newContext({
      baseURL: appOrigin,
      viewport: test.info().project.use.viewport,
    });
    manager = await browser.newContext({
      baseURL: appOrigin,
      viewport: test.info().project.use.viewport,
    });
    peer = await browser.newContext({
      baseURL: appOrigin,
      viewport: test.info().project.use.viewport,
    });
    page = await context.newPage();
    managerPage = await manager.newPage();
    const peerPage = await peer.newPage();
    await run.login(page);
    await expect(page).toHaveURL(appOrigin + "/admin");
    const deadline = await run.calendar(context!);
    const preview = await graphql(
      "mutation($input:ProjectPreviewInput!){previewProject(input:$input){previewId}}",
      {
        input: {
          name: `S19 project ${run.runId}`,
          objectives: reason(),
          deadlineDate: deadline,
        },
      },
    );
    expect(preview.errors).toBeUndefined();
    const created = await graphql(
      "mutation($input:CreateProjectInput!){createProject(input:$input){id version ownerId creatorId approvedDeadline}}",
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
    await run.login(managerPage, run.secondary);
    await expect(managerPage).toHaveURL(appOrigin + "/manager");
    await run.login(peerPage, run.peer);
    await expect(peerPage).toHaveURL(appOrigin + "/employee");
    const viewer = await run.graphql(
      peer!,
      "{viewer{employeeId}}",
      {},
      run.peer,
    );
    peerPerson = { id: viewer.data.viewer.employeeId, version: 1 };
    await role("HR");
  });
});
registerProjectCleanup(run, () => [
  [context, run.primary],
  [manager, run.secondary],
  [peer, run.peer],
]);

test("S19 HR opens a directory-first onboarding request through confirmed responsive forms", async () => {
  await check("directory-first onboarding and pending request", async () => {
    const result = await graphql(basic, {
      input: {
        requestId: crypto.randomUUID(),
        action: "EMPLOYEE_CREATE",
        name: `S19 person ${run.runId}`,
        confirm: true,
      },
    });
    expect(result.errors).toBeUndefined();
    person = { id: result.data.changeHrEmployment.entityId, version: 1 };
    await page.goto(
      "/hr/lifecycle?search=" + encodeURIComponent(`S19 person ${run.runId}`),
    );
    const form = page.locator("form").filter({
      has: page.getByRole("button", {
        name: "Open employment case",
        exact: true,
      }),
    });
    await form
      .getByRole("combobox", { name: "Employee", exact: true })
      .selectOption(person.id);
    await form
      .getByRole("combobox", { name: "Workflow", exact: true })
      .selectOption("ONBOARDING");
    await submit(form, "Open employment case");
    await expect
      .poll(async () => {
        const r = await graphql(cases);
        return r.data.employmentLifecycle.cases.some(
          (c: { employeeId: string }) => c.employeeId === person.id,
        );
      })
      .toBe(true);
    const r = await graphql(cases);
    const created = r.data.employmentLifecycle.cases.find(
      (c: { employeeId: string }) => c.employeeId === person.id,
    );
    onboarding = { id: created.id, version: created.version };
    await page.reload();
    const section = page.getByRole("region", {
      name: `S19 person ${run.runId} onboarding case`,
    });
    const action = section.locator("form");
    await action
      .getByRole("combobox", { name: "Next action", exact: true })
      .selectOption("REQUEST_ACCESS");
    await submit(action, "Record case action");
    await expect
      .poll(async () => (await row(onboarding.id)).accessState)
      .toBe("PENDING");
    const current = await row(onboarding.id);
    const denied = await graphql(command, {
      input: {
        requestId: crypto.randomUUID(),
        action: "RESOLVE_ACCESS",
        caseId: onboarding.id,
        version: current.version,
        reason: reason(),
        confirm: true,
      },
    });
    expect(denied.errors?.[0].extensions.code).toBe("FORBIDDEN");
    await responsive();
  });
});

test("S19 ADMIN verifies real account outcomes and retains declined onboarding history", async () => {
  await check(
    "ADMIN account request and honest incomplete provisioning",
    async () => {
      await role("ADMIN");
      let current = await row(onboarding.id);
      const result = await graphql(command, {
        input: {
          requestId: crypto.randomUUID(),
          action: "RESOLVE_ACCESS",
          caseId: current.id,
          version: current.version,
          reason: reason(),
          confirm: true,
        },
      });
      expect(result.errors?.[0].extensions.reason).toBe(
        "provisioning_incomplete",
      );
      current = await row(onboarding.id);
      await change("DECLINE_ACCESS", {
        caseId: current.id,
        version: current.version,
      });
      await role("HR");
      current = await row(onboarding.id);
      await change("CANCEL", { caseId: current.id, version: current.version });
      current = await row(onboarding.id);
      expect(current.state).toBe("CANCELLED");
      expect(
        current.history.some(
          (e: { action: string }) => e.action === "DECLINE_ACCESS",
        ),
      ).toBe(true);
      await page.reload();
      await responsive();
    },
  );
});

test("S19 employment transfer changes basic reporting data without granting a company role", async () => {
  await check("versioned transfer and unchanged account role", async () => {
    const unit = await graphql(basic, {
      input: {
        requestId: crypto.randomUUID(),
        action: "UNIT_CREATE",
        kind: "DEPARTMENT",
        name: `S19 department ${run.runId}`,
        confirm: true,
      },
    });
    expect(unit.errors).toBeUndefined();
    department = unit.data.changeHrEmployment.entityId;
    const opened = await change("OPEN", {
      kind: "TRANSFER",
      employeeId: peerPerson.id,
      employeeVersion: peerPerson.version,
      departmentId: department,
    });
    await change("COMPLETE", {
      caseId: opened.entityId,
      version: opened.version,
      employeeVersion: peerPerson.version,
    });
    peerPerson.version++;
    const detail = await graphql(
      "query($id:ID!){hrEmployee(id:$id){departmentId version}}",
      { id: peerPerson.id },
    );
    expect(detail.data.hrEmployee.departmentId).toBe(department);
    expect(detail.data.hrEmployee.version).toBe(peerPerson.version);
    const viewer = await run.graphql(
      peer!,
      "{viewer{companyRoles}}",
      {},
      run.peer,
    );
    expect(viewer.data.viewer.companyRoles).toEqual(["EMPLOYEE"]);
    const stale = await graphql(command, {
      input: {
        requestId: crypto.randomUUID(),
        action: "OPEN",
        kind: "TRANSFER",
        employeeId: peerPerson.id,
        employeeVersion: 1,
        reason: reason(),
        confirm: true,
      },
    });
    expect(stale.errors?.[0].extensions.reason).toBe("stale_employee");
  });
});

test("S19 ADMIN and current owner transfer project authority while retaining commitments", async () => {
  await check(
    "confirmed owner handover and immediate old-owner denial",
    async () => {
      await role("ADMIN");
      await page.goto(`/admin/projects/${project.id}/handover`);
      await expect(
        page.getByRole("heading", {
          name: "Project ownership handover",
          exact: true,
        }),
      ).toBeVisible();
      const form = page.locator("form").filter({
        has: page.getByRole("button", {
          name: "Transfer project ownership",
          exact: true,
        }),
      });
      const target = run.people("project_other_inspect").accountId;
      await form
        .getByRole("combobox", { name: "New project owner", exact: true })
        .selectOption(target);
      await form.getByLabel("Handover reason").fill(reason());
      await form
        .getByRole("checkbox", { name: "I confirm this ownership transfer." })
        .check();
      await form
        .getByRole("button", {
          name: "Transfer project ownership",
          exact: true,
        })
        .click();
      await expect(page).toHaveURL(appOrigin + "/admin/projects");
      await managerPage.goto(`/manager/projects/${project.id}/handover`);
      await expect(
        managerPage.getByRole("heading", {
          name: "Project ownership handover",
          exact: true,
        }),
      ).toBeVisible();
      await responsive(managerPage);
      const managerViewer = await run.graphql(
        manager!,
        "{viewer{employeeId}}",
        {},
        run.secondary,
      );
      const managerEmployee = managerViewer.data.viewer.employeeId;
      await role("HR");
      const counts = await graphql(
        "query($id:ID!){employmentResponsibilities(employeeId:$id){ownedProjects activeTasks activeAppointments reportingEmployees}}",
        { id: managerEmployee },
      );
      expect(counts.data.employmentResponsibilities.ownedProjects).toBe(1);
      const denied = await graphql(
        "query($id:ID!){ownershipHistory(projectId:$id){changes{id}}}",
        { id: project.id },
      );
      expect(denied.errors?.[0].extensions.code).toBe("FORBIDDEN");
      await role("ADMIN");
      const returned = await run.graphql(
        manager!,
        "mutation($input:OwnershipTransfer!){transferProjectOwnership(input:$input){entityId state}}",
        {
          input: {
            projectId: project.id,
            version: project.version + 1,
            requestId: crypto.randomUUID(),
            accountId: run.runId,
            reason: reason(),
            confirm: true,
          },
        },
        run.secondary,
      );
      expect(returned.errors).toBeUndefined();
      const lost = await run.graphql(
        manager!,
        "query($id:ID!){project(id:$id){id}}",
        { id: project.id },
        run.secondary,
      );
      expect(lost.errors?.[0].extensions.reason).toBe("project_not_found");
      await role("ADMIN");
      const state = await graphql(
        "query($id:ID!){project(id:$id){creatorId approvedDeadline ownerId version} ownershipHistory(projectId:$id){changes{id}}}",
        { id: project.id },
      );
      expect(state.data.project.creatorId).toBe(project.creatorId);
      expect(state.data.project.approvedDeadline).toBe(
        project.approvedDeadline,
      );
      expect(state.data.project.ownerId).toBe(run.runId);
      expect(state.data.ownershipHistory.changes).toHaveLength(2);
      project.version = state.data.project.version;
    },
  );
});

test("S19 offboarding requires verified ADMIN deactivation and preserves historical employment", async () => {
  await check(
    "verified access removal and offboarding completion",
    async () => {
      await role("HR");
      const assignedReport = await graphql(basic, {
        input: {
          requestId: crypto.randomUUID(),
          action: "EMPLOYEE_UPDATE",
          entityId: person.id,
          version: person.version,
          name: `S19 person ${run.runId}`,
          managerId: peerPerson.id,
          confirm: true,
        },
      });
      expect(assignedReport.errors).toBeUndefined();
      person.version++;

      let opened = await change("OPEN", {
        kind: "OFFBOARDING",
        employeeId: peerPerson.id,
        employeeVersion: peerPerson.version,
      });
      opened = await change("REQUEST_ACCESS", {
        caseId: opened.entityId,
        version: opened.version,
      });
      const premature = await graphql(command, {
        input: {
          requestId: crypto.randomUUID(),
          action: "COMPLETE",
          caseId: opened.entityId,
          version: opened.version,
          employeeVersion: peerPerson.version,
          reason: reason(),
          confirm: true,
        },
      });
      expect(premature.errors?.[0].extensions.reason).toBe(
        "admin_access_resolution_required",
      );
      await role("ADMIN");
      const peerAccount = run.people(
        "task_peer_inspect",
        run.peer.id,
      ).accountId;
      const accounts = await graphql(
        "{accountAdministration{accounts{id version}}}",
      );
      const account = accounts.data.accountAdministration.accounts.find(
        (a: { id: string }) => a.id === peerAccount,
      );
      expect(Boolean(account)).toBe(true);
      const deactivated = await graphql(
        "mutation($input:ChangeAccountInput!){changeAccount(input:$input){state}}",
        {
          input: {
            requestId: crypto.randomUUID(),
            accountId: peerAccount,
            version: account.version,
            action: "DEACTIVATE",
          },
        },
      );
      expect(deactivated.errors).toBeUndefined();
      expect(deactivated.data.changeAccount.state).toBe("COMPLETE");
      expect((await run.owned(run.peer)).enabled).toBe(false);
      opened = await change("RESOLVE_ACCESS", {
        caseId: opened.entityId,
        version: opened.version,
      });
      await role("HR");
      await page.goto("/hr/lifecycle?inspect=" + peerPerson.id);
      await expect(
        page.getByRole("heading", {
          name: "Current handover responsibilities",
        }),
      ).toBeVisible();
      const unfinished = await graphql(command, {
        input: {
          requestId: crypto.randomUUID(),
          action: "COMPLETE",
          caseId: opened.entityId,
          version: opened.version,
          employeeVersion: peerPerson.version,
          reason: reason(),
          confirm: true,
        },
      });
      expect(unfinished.errors?.[0].extensions.reason).toBe(
        "handover_incomplete",
      );
      const reassignedReport = await graphql(basic, {
        input: {
          requestId: crypto.randomUUID(),
          action: "EMPLOYEE_UPDATE",
          entityId: person.id,
          version: person.version,
          name: `S19 person ${run.runId}`,
          managerId: null,
          confirm: true,
        },
      });
      expect(reassignedReport.errors).toBeUndefined();
      person.version++;
      await change("COMPLETE", {
        caseId: opened.entityId,
        version: opened.version,
        employeeVersion: peerPerson.version,
      });
      const completed = await row(opened.entityId);
      expect(completed.state).toBe("COMPLETE");
      expect(
        completed.history.some(
          (e: { action: string }) => e.action === "RESOLVE_ACCESS",
        ),
      ).toBe(true);
      const historicalPerson = await graphql(
        "query($id:ID!){hrEmployee(id:$id){id active}}",
        { id: peerPerson.id },
      );
      expect(historicalPerson.data.hrEmployee.active).toBe(false);
      const blocked = await peer!.request.post(
        "http://127.0.0.1:8020/graphql",
        {
          headers: {
            Authorization: `Bearer ${await run.token(peer!, run.peer)}`,
          },
          data: { query: "{viewer{accountId}}" },
        },
      );
      expect(blocked.status()).toBe(403);
      await page.reload();
      await responsive();
    },
  );
});

test("S19 privacy origin checks and current HR revocation prevent further lifecycle changes", async () => {
  await check("least privilege and dynamic HR revocation", async () => {
    for (const field of ["accountId", "email", "subject", "roles"]) {
      const invalid = await graphql(`{employmentLifecycle{cases{${field}}}}`);
      expect(Boolean(invalid.errors?.length)).toBe(true);
    }
    const cross = await context!.request.post("/employment-command", {
      headers: { Origin: "https://untrusted.invalid" },
      data: { operation: "lifecycle", input: { confirm: true } },
    });
    expect(cross.status()).toBe(403);
    const before = run.people("lifecycle_inspect");
    const cookie = (await context!.cookies(appOrigin)).find(
      (c) => c.name === "taskspace_session",
    )?.value;
    expect(Boolean(cookie)).toBe(true);
    run.people("role", "EMPLOYEE");
    const blocked = await graphql(cases);
    expect(blocked.errors?.[0].extensions.code).toBe("FORBIDDEN");
    await page.goto("/hr/lifecycle");
    await expect(page).toHaveURL(appOrigin + "/access-denied");
    expect(
      (await context!.cookies(appOrigin)).find(
        (c) => c.name === "taskspace_session",
      )?.value,
    ).toBe(cookie);
    expect(run.people("lifecycle_inspect")).toEqual(before);
  });
});
