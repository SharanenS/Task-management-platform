import test from "node:test";
import assert from "node:assert/strict";
import type { TestCase, TestResult } from "@playwright/test/reporter";
import SafeReporter from "../safe-reporter.ts";
function result(message: string) {
  const reporter = new SafeReporter();
  const output: string[] = [];
  const original = console.log;
  console.log = (value: unknown) => output.push(String(value));
  try {
    reporter.onTestEnd(
      { titlePath: () => ["mobile", "HR acceptance"] } as unknown as TestCase,
      {
        status: "failed",
        duration: 0,
        steps: [],
        error: { message },
      } as unknown as TestResult,
    );
  } finally {
    console.log = original;
  }
  return {
    failure: reporter.results[0].failure,
    output: JSON.stringify(output),
  };
}
test("test diagnostics never copy authentication URLs or numeric authorization codes", () => {
  const value = result(
    "request failed https://identity.invalid/callback?code=123456&password=private-value",
  );
  assert.equal(value.failure?.exitCode, undefined);
  for (const secret of ["https://", "123456", "private-value", "password="])
    assert.equal(value.output.includes(secret), false);
});
test("worker interruptions retain only fixed exit metadata", () => {
  const value = result(
    "Worker process exited unexpectedly (code=137, signal=SIGKILL)",
  );
  assert.equal(value.failure?.category, "worker_exited");
  assert.equal(value.failure?.exitCode, "137");
  assert.equal(value.failure?.signal, "SIGKILL");
});
test("file access errors retain their fixed category without private paths", () => {
  const value = result("EACCES: open C:/private/settings.env");
  assert.equal(value.failure?.systemCode, "EACCES");
  assert.equal(value.output.includes("settings.env"), false);
});
