import { parseSummaryTask } from "./agents.js";
import { observations } from "./local.js";
import { parseRequest } from "./protocol.js";
import type { Assessment, Span } from "./trace-types.js";
import type { Request, Run } from "./types.js";

function assess(spans: Span[], winnerCorrect = true): Assessment {
  const pass = winnerCorrect && spans.every((span) => span.grade === "pass");
  return { grade: pass ? "pass" : "mismatch", spans };
}

export function assessComparison(data: Request, run: Run): Assessment {
  // Observe validates that all tasks carry the same request and results match checks.
  observations(run);
  const request = parseRequest(data);
  const input = parseRequest(run.checks[0].task.payload.packet.data);
  if (JSON.stringify(request) !== JSON.stringify(input))
    throw new TypeError("Comparison request does not match run");

  const { offers, budgetCents, maxDays } = request;
  const expected = offers.map(({ cents, days, approved }) => ({
    cost: cents <= budgetCents,
    delivery: days <= maxDays,
    policy: approved,
  }));
  const spans = run.checks.map<Span>(({ role, passed, durationMs }) => ({
    agent: role,
    grade: expected.every((row, i) => row[role] === passed[i]) ? "pass" : "mismatch",
    durationMs: Math.round(durationMs),
  }));
  // Rank from the input alone. Stable sort preserves the first offer on exact ties.
  const eligible = offers
    .map((offer, index) => ({ ...offer, index }))
    .filter(({ index }) => Object.values(expected[index]).every(Boolean))
    .sort((a, b) => a.cents - b.cents || a.days - b.days);
  return assess(spans, run.winner === (eligible[0]?.index ?? null));
}

export function assessSummary(
  values: number[],
  result: { sum: number; min: number; max: number },
): Assessment {
  parseSummaryTask({ op: "sum", values });
  let sum = 0;
  let min = values[0];
  let max = values[0];
  for (const value of values) {
    sum += value;
    if (value < min) min = value;
    if (value > max) max = value;
  }
  const boundsMatch = result.min === min && result.max === max;
  return assess([
    { agent: "sum", grade: result.sum === sum ? "pass" : "mismatch", durationMs: null },
    { agent: "bounds", grade: boundsMatch ? "pass" : "mismatch", durationMs: null },
  ]);
}
