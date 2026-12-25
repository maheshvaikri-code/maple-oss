import { registerAgent } from "./agents.js";
import { MODEL_ID, ticketFeatures, ticketLabel } from "./ticket-model.js";

export type Backend = "webgpu" | "wasm";
export type InferenceOptions = {
  backend?: Backend | "auto";
  signal?: AbortSignal;
  timeoutMs?: number;
};
export type Input = { weights: number[][]; features: number[]; backend: Backend | "auto" };
export type Prediction = { backend: Backend; scores: number[] };

export function validate(value: unknown): Input {
  if (
    !value ||
    typeof value !== "object" ||
    !("weights" in value) ||
    !("features" in value) ||
    !("backend" in value) ||
    Object.keys(value).length !== 3
  )
    throw new TypeError("Expected a linear model");
  const { weights, features, backend } = value;
  if (backend !== "auto" && backend !== "wasm" && backend !== "webgpu")
    throw new TypeError("Unknown backend");
  if (
    !Array.isArray(weights) ||
    weights.length < 2 ||
    weights.length > 8 ||
    !Array.isArray(features) ||
    !features.length ||
    features.length > 128
  )
    throw new TypeError("Invalid model shape");
  for (const row of [features, ...weights]) {
    if (
      !Array.isArray(row) ||
      row.length !== features.length ||
      row.some((n) => !Number.isFinite(n) || Math.abs(n) > 100)
    )
      throw new TypeError("Invalid model coefficients");
  }
  return { weights, features, backend };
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
  weights: number[][],
  features: number[],
  { backend = "auto", signal, timeoutMs = 8000 }: InferenceOptions = {},
) {
  const agent = registerAgent(
    new URL("./inference-worker.js", import.meta.url),
    validate,
    result,
  );
  const rows = weights.length;
  const [prediction] = await agent([{ weights, features, backend }], { signal, timeoutMs });
  if (
    prediction.scores.length !== rows ||
    (backend !== "auto" && backend !== prediction.backend)
  )
    throw new Error("Inconsistent prediction");
  return prediction;
}

export async function classify(text: string, options?: InferenceOptions) {
  const { weights, features } = ticketFeatures(text);
  const { scores, backend } = await score(weights, features, options);
  return { model: MODEL_ID, backend, label: ticketLabel(scores) };
}
