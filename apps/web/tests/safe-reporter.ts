import type {
  Reporter,
  TestCase,
  TestResult,
  FullResult,
  TestError,
  TestStep,
} from "@playwright/test/reporter";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
export default class SafeReporter implements Reporter {
  runnerFailures: { category: string; exitCode?: string; signal?: string }[] =
    [];
  private classify(error: TestError) {
    const message = error.message ?? "";
    const worker = /worker process exited unexpectedly/i.test(message);
    return {
      category: /worker process exited unexpectedly/i.test(message)
        ? "worker_exited"
        : /out of memory|heap limit/i.test(message)
          ? "out_of_memory"
          : /\b(?:EPERM|EACCES|EBUSY|EMFILE|ENFILE|ENOENT)\b/.test(message)
            ? "file_or_transport_access"
            : /Cannot read properties of undefined/i.test(message)
              ? "missing_value"
              : /timeout|timed out/i.test(message)
                ? "timeout"
                : /expect\(|AssertionError/.test(message)
                  ? "assertion"
                  : "test_or_runner_error",
      exitCode: worker
        ? message.match(/\b(?:exitCode|code)=(-?\d+|null)\b/)?.[1]
        : undefined,
      signal: worker
        ? message.match(/\bsignal=(SIG[A-Z0-9]+|null)\b/)?.[1]
        : undefined,
      systemCode: message.match(
        /\b(EPERM|EACCES|EBUSY|EMFILE|ENFILE|ENOENT|ECONNRESET|ECONNREFUSED|ETIMEDOUT)\b/,
      )?.[1],
    };
  }
  onError(error: TestError) {
    const failure = this.classify(error);
    this.runnerFailures.push(failure);
    console.log(`Runner boundary: ${JSON.stringify(failure)}`);
  }
  results: {
    title: string;
    status: string;
    durationMs: number;
    failure?: ReturnType<SafeReporter["classify"]>;
    failedSteps?: { api: string; durationMs: number; line?: number }[];
  }[] = [];
  onTestEnd(test: TestCase, result: TestResult) {
    const title = test.titlePath().filter(Boolean).join(" / ");
    const failedSteps: { api: string; durationMs: number; line?: number }[] =
      [];
    const inspect = (steps: TestStep[]) => {
      for (const step of steps) {
        if (step.category === "pw:api")
          failedSteps.push({
            api: step.title.match(/^[\w.]+/)?.[0] ?? "api",
            durationMs: step.duration,
            line: step.location?.line,
          });
        inspect(step.steps);
      }
    };
    if (result.status !== "passed") inspect(result.steps);
    this.results.push({
      title,
      status: result.status,
      durationMs: result.duration,
      ...(result.error ? { failure: this.classify(result.error) } : {}),
      ...(failedSteps.length ? { failedSteps } : {}),
    });
    console.log(`${result.status}: ${title}`);
    if (result.status !== "passed") {
      if (result.error)
        console.log(
          `Failure category: ${JSON.stringify(this.classify(result.error))}`,
        );
      const location = result.error?.location;
      console.log(
        location
          ? `Failure at ${location.file.split(/[\\/]/).pop()}:${location.line}`
          : "Authentication boundary failed; private diagnostics omitted.",
      );
    }
  }
  onEnd(result: FullResult) {
    const report = {
      status: result.status,
      selected: this.results.length,
      passed: this.results.filter((x) => x.status === "passed").length,
      skipped: this.results.filter((x) => x.status === "skipped").length,
      results: this.results,
      runnerFailures: this.runnerFailures,
    };
    const dir = resolve("test-results");
    mkdirSync(dir, { recursive: true });
    writeFileSync(
      resolve(dir, "s1-acceptance.json"),
      JSON.stringify(report, null, 2),
    );
    console.log(
      `Authentication acceptance: ${report.passed}/${report.selected} passed; ${report.skipped} skipped.`,
    );
  }
}
