import { serveAgent } from "./agents.js";
import { validate, type Prediction } from "./inference.js";
import { gpuScores } from "./gpu.js";
import { wasmScores } from "./wasm.js";

serveAgent(validate, async ({ weights, features, backend }): Promise<Prediction> => {
  if (backend !== "wasm") {
    try {
      const scores = await gpuScores(weights, features);
      if (scores.length !== weights.length || !scores.every(Number.isFinite))
        throw new Error("Invalid GPU scores");
      return { backend: "webgpu", scores };
    } catch (error) {
      if (backend === "webgpu") throw error;
    }
  }
  return { backend: "wasm", scores: await wasmScores(weights, features) };
});
