import {
  providerClient,
  type ProviderRequestOptions,
  type ProviderResponse,
} from "./provider-request";
import { execFileSync } from "node:child_process";
import { randomBytes, randomUUID } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { createClient } from "redis";
import {
  expect,
  test,
  type APIResponse,
  type BrowserContext,
  type Page,
} from "@playwright/test";
import { storageKey } from "../../src/shared/auth/policy";
export const appOrigin = "http://127.0.0.1:3020";
const providerOrigin = "http://127.0.0.1:8180";
const providerFetch = providerClient(providerOrigin);
const realm = "taskspace-portals";
export class ProjectAcceptance {
  runId = randomUUID();
  primary = {
    id: "",
    username: `s1-${this.runId}`,
    password: randomBytes(32).toString("base64url"),
    earliest: 0,
    latest: 0,
  };
  secondary = {
    id: "",
    username: `s7-${this.runId}`,
    password: randomBytes(32).toString("base64url"),
    earliest: 0,
    latest: 0,
  };
  peer = {
    id: "",
    username: `s11-${this.runId}`,
    password: randomBytes(32).toString("base64url"),
    earliest: 0,
    latest: 0,
  };
  peerAccountCreated = false;
  uncertainIdentity: typeof this.primary | undefined;
  privateSecrets: Record<string, string> = JSON.parse(
    readFileSync(resolve("../../.local/auth/development.json"), "utf8"),
  );
  primaryAccountCreated = false;
  secondaryAccountCreated = false;
  bearer = "";
  grants: string[] = [];
  bootstrapId = "";
  boundary = "initialization";
  diagnosticScope:
    | "s7"
    | "s8"
    | "s9"
    | "s10"
    | "s11"
    | "s12"
    | "s13"
    | "s14"
    | "s15"
    | "s16"
    | "s17"
    | "s18"
    | "s19"
    | "s20" = "s7";
  receiptPath = resolve(`../../.local/auth/runs/${this.runId}.json`);
  write(status: string, extra: Record<string, unknown> = {}) {
    mkdirSync(resolve("../../.local/auth/runs"), { recursive: true });
    writeFileSync(
      this.receiptPath,
      JSON.stringify(
        {
          runId: this.runId,
          status,
          realm,
          username: this.primary.username,
          userId: this.primary.id,
          secondaryUserId: this.secondary.id,
          peerUserId: this.peer.id,
          peerCreatedEarliest: this.peer.earliest,
          peerCreatedLatest: this.peer.latest,
          primaryCreatedEarliest: this.primary.earliest,
          primaryCreatedLatest: this.primary.latest,
          secondaryCreatedEarliest: this.secondary.earliest,
          secondaryCreatedLatest: this.secondary.latest,
          ...extra,
        },
        null,
        2,
      ),
    );
  }
  async renew() {
    const requesting = Date.now();
    let response: ProviderResponse;
    try {
      response = await providerFetch(
        `${providerOrigin}/realms/master/protocol/openid-connect/token`,
        {
          method: "POST",
          body: new URLSearchParams({
            grant_type: "password",
            client_id: "admin-cli",
            username: "portal-bootstrap",
            password: this.privateSecrets.AUTH_BOOTSTRAP_PASSWORD,
          }),
          signal: AbortSignal.timeout(5000),
        },
      );
    } catch (error) {
      const category =
        error instanceof DOMException && error.name === "TimeoutError"
          ? "timeout"
          : (String(error).match(
              /\b(EACCES|ECONNRESET|ETIMEDOUT|ECONNREFUSED)\b/,
            )?.[1] ?? "request_unavailable");
      throw new Error(
        `Project fixture operator token request did not complete: ${category}; remote request ${Date.now() - requesting}ms`,
      );
    }
    if (!response.ok)
      throw new Error("Project fixture authorization unavailable");
    const value = await response.json();
    this.bearer = value.access_token;
    if (value.refresh_token) this.grants.push(value.refresh_token);
  }
  async admin(path: string, options: ProviderRequestOptions = {}) {
    let response = await providerFetch(
      `${providerOrigin}/admin/realms/${path}`,
      {
        ...options,
        headers: {
          Authorization: `Bearer ${this.bearer}`,
          "Content-Type": "application/json",
        },
        signal: AbortSignal.timeout(5000),
      },
    );
    if (response.status === 401) {
      await this.renew();
      response = await providerFetch(`${providerOrigin}/admin/realms/${path}`, {
        ...options,
        headers: {
          Authorization: `Bearer ${this.bearer}`,
          "Content-Type": "application/json",
        },
        signal: AbortSignal.timeout(5000),
      });
    }
    if (!response.ok)
      throw new Error(
        `Project fixture identity operation failed (${response.status})`,
      );
    return response;
  }
  async resolveUncertainIdentity() {
    const identity = this.uncertainIdentity;
    if (!identity) return;
    const rows = await (
      await this.admin(
        `${realm}/users?username=${encodeURIComponent(identity.username)}&exact=true`,
      )
    ).json();
    expect(rows.length).toBeLessThanOrEqual(1);
    if (!rows.length) return;
    const row = rows[0];
    expect(
      row.username === identity.username &&
        row.email === `${identity.username}@example.invalid` &&
        row.attributes?.taskspaceAcceptanceRun?.[0] === this.runId &&
        identity.earliest - 1000 <= row.createdTimestamp &&
        row.createdTimestamp <= identity.latest + 1000 &&
        /^[0-9a-f-]{36}$/.test(row.id),
    ).toBe(true);
    identity.id = row.id;
    this.write("identity-creation-resolved");
    await this.owned(identity);
  }
  async owned(identity = this.primary) {
    const value = await (
      await this.admin(`${realm}/users/${identity.id}`)
    ).json();
    const proof = JSON.parse(readFileSync(this.receiptPath, "utf8"));
    expect(
      proof.runId === this.runId &&
        [proof.userId, proof.secondaryUserId, proof.peerUserId].includes(
          identity.id,
        ) &&
        value.id === identity.id &&
        value.username === identity.username &&
        value.email === `${identity.username}@example.invalid` &&
        value.attributes?.taskspaceAcceptanceRun?.[0] === this.runId &&
        identity.earliest - 1000 <= value.createdTimestamp &&
        value.createdTimestamp <= identity.latest + 1000,
    ).toBe(true);
    return value;
  }
  private containers = new Map<string, string>();
  container(service: string) {
    const cached = this.containers.get(service);
    const ids = cached
      ? [cached]
      : execFileSync(
          "docker",
          [
            "ps",
            "-q",
            "--filter",
            "label=com.docker.compose.project=taskspace-portals-development",
            "--filter",
            `label=com.docker.compose.service=${service}`,
          ],
          { encoding: "utf8" },
        )
          .trim()
          .split(/\s+/);
    if (ids.length !== 1 || !/^[a-f0-9]{12,64}$/.test(ids[0]))
      throw new Error("Project fixture service ownership ambiguous");
    const item = JSON.parse(
      execFileSync("docker", ["inspect", ids[0]], { encoding: "utf8" }),
    )[0];
    if (
      !/^[a-f0-9]{64}$/.test(item.Id) ||
      !item.Id.startsWith(ids[0]) ||
      item.Config.Labels["com.docker.compose.project"] !==
        "taskspace-portals-development" ||
      item.Config.Labels["com.docker.compose.service"] !== service ||
      !item.State.Running ||
      item.State.Health.Status !== "healthy"
    )
      throw new Error("Project fixture service health/ownership mismatch");
    // Keep the immutable ID; every use still rechecks ownership and current health.
    this.containers.set(service, item.Id);
    return item.Id;
  }
  people(action: string, value?: string) {
    return JSON.parse(
      execFileSync(
        "docker",
        [
          "exec",
          "-i",
          this.container("people"),
          "python",
          "-c",
          readFileSync(resolve("../../tests/account_entry/fixture.py"), "utf8"),
        ],
        {
          input: JSON.stringify({
            runId: this.runId,
            subject: this.primary.id,
            username: this.primary.username,
            action,
            value,
          }),
          encoding: "utf8",
        },
      ),
    );
  }
  work(action: "inspect" | "cleanup") {
    return JSON.parse(
      execFileSync(
        "docker",
        [
          "exec",
          "-i",
          this.container("project-work"),
          "python",
          "-c",
          readFileSync(resolve("../../tests/projects/fixture.py"), "utf8"),
        ],
        {
          input: JSON.stringify({
            runId: this.runId,
            action,
            peerSubject: this.peer.id || null,
          }),
          encoding: "utf8",
        },
      ),
    );
  }
  reports(action: "inspect" | "cleanup") {
    return JSON.parse(
      execFileSync(
        "docker",
        [
          "exec",
          "-i",
          this.container("jobs"),
          "python",
          "-c",
          readFileSync(resolve("../../tests/reporting/fixture.py"), "utf8"),
        ],
        {
          input: JSON.stringify({
            runId: this.runId,
            action,
            subjects: [this.primary.id, this.secondary.id, this.peer.id].filter(
              Boolean,
            ),
          }),
          encoding: "utf8",
        },
      ),
    );
  }
  async setup(withTaskPeer = false) {
    this.write("initializing");
    await this.renew();
    const admins = await (
      await this.admin("master/users?username=portal-bootstrap&exact=true")
    ).json();
    expect(admins.length).toBe(1);
    this.bootstrapId = admins[0].id;
    for (const identity of [
      this.primary,
      this.secondary,
      ...(withTaskPeer ? [this.peer] : []),
    ]) {
      identity.earliest = Date.now();
      let response: ProviderResponse;
      try {
        response = await this.admin(`${realm}/users`, {
          method: "POST",
          body: JSON.stringify({
            username: identity.username,
            email: `${identity.username}@example.invalid`,
            emailVerified: true,
            firstName: identity === this.primary ? "Acceptance" : "Project",
            lastName: identity === this.primary ? "Account" : "Manager",
            enabled: true,
            attributes: { taskspaceAcceptanceRun: [this.runId] },
            credentials: [
              { type: "password", value: identity.password, temporary: false },
            ],
          }),
        });
      } catch (error) {
        identity.latest = Date.now();
        this.uncertainIdentity = identity;
        this.write("identity-creation-uncertain");
        const status = String(error).match(
          /identity operation failed \((\d{3})\)/,
        )?.[1];
        const category = status
          ? `HTTP ${status}`
          : error instanceof DOMException && error.name === "TimeoutError"
            ? "timeout"
            : (String(error).match(
                /\b(EACCES|ECONNRESET|ETIMEDOUT|ECONNREFUSED)\b/,
              )?.[1] ?? "request_unavailable");
        throw new Error(
          `Project fixture identity creation response did not complete: ${category}`,
        );
      }
      identity.latest = Date.now();
      identity.id = response.headers.get("location")?.split("/").pop() ?? "";
      expect(/^[0-9a-f-]{36}$/.test(identity.id)).toBe(true);
      this.write("identities-created");
      await this.owned(identity);
    }
    this.people("create");
    this.primaryAccountCreated = true;
    await this.owned(this.secondary);
    const secondary = this.people("project_other_create", this.secondary.id);
    expect(secondary.subject).toBe(this.secondary.id);
    this.secondaryAccountCreated = true;
    if (withTaskPeer) {
      await this.owned(this.peer);
      expect(this.people("task_peer_create", this.peer.id).subject).toBe(
        this.peer.id,
      );
      this.peerAccountCreated = true;
    }
    this.people("role", "ADMIN");
    this.write("ready");
  }
  ownerFixture(
    projectId: string,
    action: "seed" | "refresh",
    escalationId?: string,
  ) {
    return JSON.parse(
      execFileSync(
        "docker",
        [
          "exec",
          "-i",
          this.container("project-work"),
          "python",
          "-c",
          readFileSync(
            resolve("../../tests/projects/owner_fixture.py"),
            "utf8",
          ),
        ],
        {
          input: JSON.stringify({
            runId: this.runId,
            projectId,
            action,
            escalationId,
          }),
          encoding: "utf8",
        },
      ),
    );
  }
  async calendar(context: BrowserContext) {
    let workspace = await this.graphql(
      context,
      "{companyCalendar{current{id config{timezone week{weekday working opens closes} holidays{date label} exceptions{date label working opens closes}}}}}",
    );
    expect(workspace.errors).toBeUndefined();
    if (!workspace.data.companyCalendar.current) {
      const config = {
        timezone: "Etc/UTC",
        week: Array.from({ length: 7 }, (_, i) => ({
          weekday: i + 1,
          working: i < 5,
          opens: i < 5 ? "09:00" : null,
          closes: i < 5 ? "17:00" : null,
        })),
        holidays: [
          { date: "2099-12-31", label: `Project calendar ${this.runId}` },
        ],
        exceptions: [],
      };
      const preview = await this.graphql(
        context,
        "mutation($input:CalendarConfigurationInput!){previewCompanyCalendar(input:$input){previewId}}",
        { input: config },
      );
      expect(preview.errors).toBeUndefined();
      const published = await this.graphql(
        context,
        "mutation($input:PublishCalendarInput!){publishCompanyCalendar(input:$input){id}}",
        {
          input: {
            requestId: randomUUID(),
            previewId: preview.data.previewCompanyCalendar.previewId,
            confirm: true,
          },
        },
      );
      expect(published.errors).toBeUndefined();
      workspace = await this.graphql(
        context,
        "{companyCalendar{current{id config{timezone week{weekday working} holidays{date} exceptions{date working}}}}}",
      );
    }
    return workingDate(workspace.data.companyCalendar.current.config);
  }
  async login(page: Page, identity = this.primary) {
    await page.goto("/sign-in");
    await page
      .getByRole("button", { name: "Continue to sign in", exact: true })
      .click();
    await page.locator("#username").fill(identity.username);
    await page.locator("#password").fill(identity.password);
    await page.locator("#kc-login").click();
  }
  async token(context: BrowserContext, identity = this.primary) {
    const cookie = (await context.cookies(appOrigin)).find(
      (c) => c.name === "taskspace_session",
    );
    expect(Boolean(cookie)).toBe(true);
    const client = createClient({
      url: `redis://:${this.privateSecrets.AUTH_REDIS_PASSWORD}@127.0.0.1:6381/0`,
    });
    client.on("error", () => {});
    await client.connect();
    try {
      const raw = await client.get(storageKey("session", cookie!.value));
      expect(Boolean(raw)).toBe(true);
      const record = JSON.parse(raw!);
      expect(record.subject === identity.id).toBe(true);
      return record.accessToken as string;
    } finally {
      await client.quit();
    }
  }
  async graphql(
    context: BrowserContext,
    query: string,
    variables: Record<string, unknown> = {},
    identity = this.primary,
  ) {
    const operation =
      query.match(/^\s*(?:query|mutation)\s*\(\$\w+:\s*(\w+)/)?.[1] ?? "viewer";
    const bearer = await this.token(context, identity);
    let response: APIResponse;
    try {
      response = await context.request.post("http://127.0.0.1:8020/graphql", {
        headers: { Authorization: `Bearer ${bearer}`, "X-Actor-Role": "ADMIN" },
        data: { query, variables },
      });
    } catch (error) {
      const category =
        String(error).match(/\b(ECONNRESET|ETIMEDOUT|ECONNREFUSED)\b/)?.[1] ??
        "request_unavailable";
      throw new Error(
        `Project GraphQL request for ${operation} failed: ${category}`,
      );
    }
    expect(
      response.status(),
      `Project GraphQL transport for ${operation}`,
    ).toBe(200);
    return response.json();
  }
  async sessions(context: BrowserContext, identity = this.primary) {
    const client = createClient({
      url: `redis://:${this.privateSecrets.AUTH_REDIS_PASSWORD}@127.0.0.1:6381/0`,
    });
    client.on("error", () => {});
    await client.connect();
    try {
      for (const cookie of await context.cookies(appOrigin)) {
        const kind =
          cookie.name === "taskspace_session"
            ? "session"
            : cookie.name === "taskspace_transaction"
              ? "transaction"
              : null;
        if (!kind) continue;
        const key = storageKey(kind, cookie.value);
        const raw = await client.get(key);
        if (raw) {
          const record = JSON.parse(raw);
          expect(
            kind === "session"
              ? record.subject === identity.id
              : record.createdAt >= identity.earliest &&
                  record.createdAt <= Date.now(),
          ).toBe(true);
          await client.del(key);
        }
        expect(await client.exists(key)).toBe(0);
      }
    } finally {
      await client.quit();
    }
  }
  diagnostic(error: unknown, project: string, stage = this.boundary) {
    let message =
      error instanceof Error ? error.message : "Project boundary failed";
    for (const secret of [
      this.primary.password,
      this.secondary.password,
      this.peer.password,
      ...Object.values(this.privateSecrets),
    ])
      message = message.split(secret).join("[private]");
    message = message
      .replace(
        /(?:authorization|cookie|set-cookie):[^\r\n]*/gi,
        "[private header omitted]",
      )
      .replace(
        /eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g,
        "[private token omitted]",
      )
      .replace(/https?:\/\/[^\s<>]+/g, "[address omitted]")
      .slice(0, 2000);
    mkdirSync(resolve(`../../test-results/reports/${this.diagnosticScope}`), {
      recursive: true,
    });
    writeFileSync(
      resolve(
        `../../test-results/reports/${this.diagnosticScope}/${this.runId}-${randomUUID()}.json`,
      ),
      JSON.stringify({ stage, project, message }, null, 2),
    );
  }
  checkpoint(project: string) {
    mkdirSync(resolve(`../../test-results/reports/${this.diagnosticScope}`), {
      recursive: true,
    });
    writeFileSync(
      resolve(
        `../../test-results/reports/${this.diagnosticScope}/${this.runId}-boundary.json`,
      ),
      JSON.stringify({ stage: this.boundary, project }, null, 2),
    );
  }
  requiresLifecycleCleanup = false;
  requiresReportCleanup = false;
  reportCleanupVerified = false;
  lifecycleCleanupVerified = false;
  requiresOrganizationCleanup = false;
  organizationCleanupVerified = false;
  cleanupFailure: unknown;
  requiresSessionCleanup = false;
  sessionCleanupVerified = false;
  cleanupProof = {
    domain: false,
    peer: false,
    accounts: false,
    identities: false,
    bootstrap: false,
    grants: true,
  };
  cleanupTimings: Record<string, number> = {};
  async cleanupPart(
    part: "domain" | "peer" | "accounts" | "identities" | "operator",
  ) {
    const started = Date.now();
    try {
      if (part === "domain") {
        await this.resolveUncertainIdentity();
        expect(Boolean(this.primary.id)).toBe(true);
        await this.owned();
        if (this.secondary.id) await this.owned(this.secondary);
        if (this.peer.id) await this.owned(this.peer);
        if (this.requiresReportCleanup) {
          expect(this.reports("cleanup").cleaned).toBe(true);
          const reports = this.reports("inspect");
          expect(reports.jobs === 0 && reports.outbox === 0).toBe(true);
          this.reportCleanupVerified = true;
        }
        if (this.requiresLifecycleCleanup) {
          expect(this.people("lifecycle_cleanup").cleaned).toBe(true);
          const lifecycle = this.people("lifecycle_inspect");
          expect(lifecycle.cases).toBe(0);
          expect(lifecycle.events).toBe(0);
          expect(lifecycle.accountAudits).toBe(0);
          this.lifecycleCleanupVerified = true;
        }
        if (this.requiresOrganizationCleanup) {
          expect(this.people("organization_cleanup").cleaned).toBe(true);
          const organization = this.people("organization_inspect");
          expect(organization.employees).toHaveLength(0);
          expect(organization.auditCount).toBe(0);
          this.organizationCleanupVerified = true;
        }
        expect(this.work("cleanup").cleaned).toBe(true);
        const check = this.work("inspect");
        expect(
          check.projects === 0 &&
            check.previews === 0 &&
            check.versions === 0 &&
            check.calendarPreviews === 0 &&
            check.memberships === 0 &&
            check.membershipChanges === 0 &&
            check.ownershipChanges === 0 &&
            check.coordinationResponses === 0 &&
            check.coordinationRecords === 0 &&
            check.coordinationRecipients === 0 &&
            check.coordinationFollowUps === 0 &&
            check.ownerRows === 0 &&
            check.taskRows === 0 &&
            check.scheduleRows === 0 &&
            check.reviewRows === 0 &&
            check.extensionRows === 0,
        ).toBe(true);
        this.cleanupProof.domain = true;
      } else if (part === "peer") {
        expect(this.cleanupProof.domain).toBe(true);
        if (this.peer.id) {
          expect(this.people("task_peer_cleanup", this.peer.id).cleaned).toBe(
            true,
          );
          expect(this.people("task_peer_inspect", this.peer.id).absent).toBe(
            true,
          );
        }
        this.cleanupProof.peer = true;
      } else if (part === "accounts") {
        expect(this.cleanupProof.domain && this.cleanupProof.peer).toBe(true);
        if (!this.people("inspect").absent) {
          expect(this.people("project_other_cleanup").cleaned).toBe(true);
          expect(this.people("cleanup").cleaned).toBe(true);
        } else {
          expect(
            !this.primaryAccountCreated &&
              !this.secondaryAccountCreated &&
              !this.peerAccountCreated,
          ).toBe(true);
        }
        this.cleanupProof.accounts = true;
      } else if (part === "identities") {
        await this.resolveUncertainIdentity();
        expect(
          this.cleanupProof.domain &&
            this.cleanupProof.peer &&
            this.cleanupProof.accounts,
        ).toBe(true);
        for (const identity of [this.peer, this.secondary, this.primary]) {
          if (!identity.id) continue;
          await this.owned(identity);
          await this.admin(`${realm}/users/${identity.id}`, {
            method: "DELETE",
          });
          const response = await providerFetch(
            `${providerOrigin}/admin/realms/${realm}/users/${identity.id}`,
            {
              headers: { Authorization: `Bearer ${this.bearer}` },
              signal: AbortSignal.timeout(5000),
            },
          );
          expect(response.status).toBe(404);
        }
        if (this.uncertainIdentity) {
          const remaining = await (
            await this.admin(
              `${realm}/users?username=${encodeURIComponent(this.uncertainIdentity.username)}&exact=true`,
            )
          ).json();
          expect(remaining).toEqual([]);
        }
        this.cleanupProof.identities = true;
      } else {
        let failure: unknown;
        try {
          const admins = await (
            await this.admin(
              "master/users?username=portal-bootstrap&exact=true",
            )
          ).json();
          this.cleanupProof.bootstrap =
            admins.length === 1 &&
            admins[0].id === this.bootstrapId &&
            admins[0].enabled;
          expect(this.cleanupProof.bootstrap).toBe(true);
        } catch (error) {
          failure = error;
        } finally {
          for (const token of this.grants) {
            try {
              const response = await providerFetch(
                `${providerOrigin}/realms/master/protocol/openid-connect/logout`,
                {
                  method: "POST",
                  body: new URLSearchParams({
                    client_id: "admin-cli",
                    refresh_token: token,
                  }),
                  signal: AbortSignal.timeout(5000),
                },
              );
              if (response.status !== 204)
                throw new Error("Project operator grant cleanup failed");
            } catch (error) {
              this.cleanupProof.grants = false;
              failure ??= error;
            }
          }
        }
        if (failure) throw failure;
      }
    } catch (error) {
      this.cleanupFailure ??= error;
      throw error;
    } finally {
      this.cleanupTimings[part] = Date.now() - started;
    }
  }
  finishCleanup() {
    const proof = this.cleanupProof;
    const clean =
      !this.cleanupFailure &&
      Object.values(proof).every(Boolean) &&
      (!this.requiresSessionCleanup || this.sessionCleanupVerified);
    this.write(clean ? "cleaned" : "blocked", {
      reportCleanupVerified: this.requiresReportCleanup
        ? this.reportCleanupVerified
        : undefined,
      lifecycleCleanupVerified: this.requiresLifecycleCleanup
        ? this.lifecycleCleanupVerified
        : undefined,
      identityRemoved: proof.identities,
      peerIdentityRemoved: this.peer.id ? proof.identities : undefined,
      peerAccountRemoved: this.peer.id ? proof.peer : undefined,
      accountRemoved: proof.accounts,
      bootstrapPreserved: proof.bootstrap,
      grantsRevoked: proof.grants,
      projectsCleanupVerified: proof.domain,
      membershipCleanupVerified: proof.domain,
      coordinationCleanupVerified: proof.domain,
      ownerCleanupVerified: proof.domain,
      taskCleanupVerified: proof.domain,
      scheduleCleanupVerified: proof.domain,
      reviewCleanupVerified: proof.domain,
      extensionCleanupVerified: proof.domain,
      calendarCleanupVerified: proof.domain,
      organizationCleanupVerified: this.requiresOrganizationCleanup
        ? this.organizationCleanupVerified
        : true,
      cleanupTimingsMs: this.cleanupTimings,
      sessionCleanupVerified: this.requiresSessionCleanup
        ? this.sessionCleanupVerified
        : undefined,
    });
    if (this.cleanupFailure) throw this.cleanupFailure;
    expect(clean).toBe(true);
  }
  async cleanup() {
    for (const part of [
      "domain",
      "peer",
      "accounts",
      "identities",
      "operator",
    ] as const) {
      try {
        await this.cleanupPart(part);
      } catch {
        continue;
      }
    }
    this.finishCleanup();
  }
}

export function registerProjectCleanup(
  run: ProjectAcceptance,
  contexts: () => ReadonlyArray<
    readonly [BrowserContext | undefined, ProjectAcceptance["primary"]]
  >,
) {
  run.requiresSessionCleanup = true;
  test.afterAll("remove owned browser sessions", async () => {
    let index = 0;
    for (const [context, identity] of contexts()) {
      index++;
      if (!context) continue;
      run.boundary = `cleanup application session ${index}`;
      run.checkpoint(test.info().project.name);
      try {
        await run.sessions(context, identity);
      } catch (error) {
        run.cleanupFailure ??= error;
        run.diagnostic(error, test.info().project.name);
      }
      try {
        await context.close();
      } catch (error) {
        run.cleanupFailure ??= error;
        run.diagnostic(error, test.info().project.name);
      }
    }
    run.sessionCleanupVerified = !run.cleanupFailure;
  });
  for (const part of [
    "domain",
    "peer",
    "accounts",
    "identities",
    "operator",
  ] as const) {
    test.afterAll(`verify owned ${part} cleanup`, async () => {
      run.boundary = `cleanup ${part}`;
      run.checkpoint(test.info().project.name);
      try {
        await run.cleanupPart(part);
      } catch (error) {
        run.diagnostic(error, test.info().project.name);
      }
    });
  }
  test.afterAll("verify complete cleanup receipt", () => {
    run.boundary = "cleanup receipt";
    run.checkpoint(test.info().project.name);
    try {
      run.finishCleanup();
    } catch (error) {
      run.diagnostic(error, test.info().project.name);
      throw error;
    }
  });
}

export function workingDate(config: {
  week: { weekday: number; working: boolean }[];
  holidays: { date: string }[];
  exceptions: { date: string; working: boolean }[];
}) {
  const date = new Date("2030-01-07T00:00:00Z");
  for (let i = 0; i < 3660; i++) {
    const iso = date.toISOString().slice(0, 10);
    const exception = config.exceptions.find((r) => r.date === iso);
    const weekday = date.getUTCDay() || 7;
    const working = exception
      ? exception.working
      : !config.holidays.some((r) => r.date === iso) &&
        config.week.find((r) => r.weekday === weekday)?.working;
    if (working) return iso;
    date.setUTCDate(date.getUTCDate() + 1);
  }
  throw new Error("No eligible deadline in the tested calendar window");
}
