import { parseSummaryTask, serveAgent } from "./agents.js";

serveAgent(parseSummaryTask, ({ op, values }) =>
  op === "sum"
    ? values.reduce((total, value) => total + value, 0)
    : { min: Math.min(...values), max: Math.max(...values) },
);
