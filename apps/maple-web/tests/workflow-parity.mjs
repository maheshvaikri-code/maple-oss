import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import test from "node:test";
import { runNetwork, validateNetwork } from "../dist/networks.js";

// Independent expectations keep a changed converter and corpus from agreeing
// on a silently flattened fork or a missing boundary case.
const fork = [["start"], ["left", "right"], ["end"]];
const cases = [
  [["solo"]],
  [["prepare"], ["review"], ["finish"]],
  fork,
  [["start"], ["a", "b"], ["merge"], ["c", "d"], ["done"]],
  [["start"], ["a", "b", "c", "d", "e", "f", "g", "h"], ["end"]],
  Array.from({ length: 16 }, (_, i) => ["n" + i]),
];

function expectedPlan(waves) {
  const nodes = waves.flatMap((wave, i) =>
    wave.map((id) => ({
      id,
      capability: "trial-" + id,
      after: waves[i - 1] ?? [],
    })),
  );
  return {
    version: 1,
    name: "migration",
    maxTokens: 16,
    timeoutMs: 5000,
    maxSteps: nodes.length,
    output: waves.at(-1)[0],
    nodes,
  };
}

function checkPlan(raw, waves) {
  const expected = expectedPlan(waves);
  assert.deepEqual(raw, expected);
  const parsed = validateNetwork(raw);
  assert.deepEqual(parsed, expected);
  return parsed;
}

test("reject migration drift even for SDK-valid networks", () => {
  for (const mutate of [
    (web) => (web.nodes[2].after = []),
    (web) => (web.nodes[1].capability = "trial-right"),
    (web) => (web.maxSteps += 1),
    (web) => (web.timeoutMs -= 1),
    (web) => (web.maxTokens -= 1),
  ]) {
    const web = structuredClone(expectedPlan(fork));
    mutate(web);
    validateNetwork(web);
    assert.throws(() => checkPlan(web, fork), assert.AssertionError);
  }
});

async function verifyRun(web, waves) {
  const events = [];
  const handlers = new Map();
  for (const { id, capability, after } of web.nodes) {
    handlers.set(capability, async ({ results }) => {
      assert.deepEqual(
        Object.entries(results).sort(),
        after.map((key) => [key, key]),
      );
      return { text: id, tokens: 1 };
    });
  }
  const result = await runNetwork(web, "", handlers, {
    onEvent: (event) => events.push(event),
  });
  assert.deepEqual(result, {
    output: web.output,
    steps: web.nodes.length,
    tokens: web.nodes.length,
  });

  // Completion order within one wave is immaterial. No later step can start
  // before every branch of this wave has completed.
  for (const wave of waves) {
    const group = events.splice(0, 2 * wave.length);
    for (const state of ["started", "completed"]) {
      const ids = group.filter((e) => e.state === state).map((e) => e.id);
      assert.deepEqual(ids.sort(), wave);
    }
  }
  assert.deepEqual(events, []);
}

async function verifyFailure(web) {
  const calls = [];
  const handlers = new Map(
    web.nodes.map(({ id, capability }) => [
      capability,
      async () => {
        calls.push(id);
        if (id === "right") throw new Error("synthetic failure");
        return { text: id, tokens: 1 };
      },
    ]),
  );
  await assert.rejects(runNetwork(web, "", handlers), /Network handler failed/);
  assert.ok(calls.includes("right"));
  assert.ok(!calls.includes("end"));
}

test("a failed synthetic branch prevents the SDK join", async () => {
  await verifyFailure(checkPlan(expectedPlan(fork), fork));
});

test("Core and Web SDK runs honor the same dependency barriers", async () => {
  const raw = execFileSync(
    process.env.PYTHON || "python",
    ["-m", "tools.workflow_parity", "--vectors"],
    {
      cwd: new URL("../../../", import.meta.url),
      timeout: 30000,
      maxBuffer: 65536,
      encoding: "utf8",
    },
  );
  const vectors = JSON.parse(raw);
  assert.ok(Array.isArray(vectors));
  assert.deepEqual(vectors.map((v) => v.waves), cases);
  for (const [i, vector] of vectors.entries()) {
    assert.deepEqual(Object.keys(vector).sort(), ["waves", "web"]);
    const web = checkPlan(vector.web, cases[i]);
    await verifyRun(web, cases[i]);
    if (cases[i] === fork) await verifyFailure(web);
  }
});
