import { registerAgent } from "./agents.js";
export { MODEL_ID, ticketFeatures, ticketLabel } from "./ticket-model.js";

export type Backend = "webgpu" | "wasm";
export type InferenceOptions = {
  backend?: Backend | "auto";
  signal?: AbortSignal;
  timeoutMs?: number;
};
type Input = { packed: string; columns: number; backend: Backend | "auto" };
export type Prediction = { backend: Backend; scores: number[] };

export function validate(value: unknown): Input {
  if (
    !value ||
    typeof value !== "object" ||
    !("packed" in value) ||
    !("columns" in value) ||
    !("backend" in value) ||
    Object.keys(value).length !== 3
  )
    throw new TypeError("Expected packed matrix");
  const { packed, columns, backend } = value;
  if (backend !== "auto" && backend !== "wasm" && backend !== "webgpu")
    throw new TypeError("Unknown backend");
  if (
    typeof packed !== "string" ||
    packed.length > 12288 ||
    typeof columns !== "number" ||
    !Number.isInteger(columns) ||
    columns < 1 ||
    columns > 128
  )
    throw new TypeError("Invalid shape");
  const rows = atob(packed).length / (8 * columns) - 1;
  if (!Number.isInteger(rows) || rows < 2 || rows > 8) throw new TypeError("Invalid rows");
  return { packed, columns, backend };
}

function result(value: unknown): Prediction {
  if (
    !value ||
    typeof value !== "object" ||
    !("backend" in value) ||
    !("scores" in value) ||
    Object.keys(value).length !== 2
  )
    throw new TypeError("Invalid prediction");
  const { backend, scores } = value;
  if (
    (backend !== "wasm" && backend !== "webgpu") ||
    !Array.isArray(scores) ||
    scores.length < 2 ||
    scores.length > 8 ||
    !scores.every(Number.isFinite)
  )
    throw new TypeError("Invalid scores");
  return { scores, backend };
}

export async function score(
  packed: string,
  columns: number,
  { backend = "auto", signal, timeoutMs = 8000 }: InferenceOptions = {},
) {
  const agent = registerAgent(
    new URL("./inference-worker.js", import.meta.url),
    validate,
    result,
  );
  const rows = atob(packed).length / (8 * columns) - 1;
  const [prediction] = await agent([{ packed, columns, backend }], { signal, timeoutMs });
  if (
    prediction.scores.length !== rows ||
    (backend !== "auto" && backend !== prediction.backend)
  )
    throw new Error("Inconsistent prediction");
  return prediction;
}
