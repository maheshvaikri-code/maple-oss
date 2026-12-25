import type { Handler } from "./network.js";

// A model can choose from a fixed registry, never supply executable code or a URL.
// One graph step allows at most four distinct delegates and five decisions.
export function supervisor(
  decide: Handler,
  specialists: ReadonlyMap<string, Handler>,
): Handler {
  const roster = new Map(specialists);
  if (
    roster.size > 4 ||
    [...roster].some(
      ([id, fn]) =>
        !/^([a-z][a-z0-9-]{0,63})$/.test(id) || typeof fn !== "function",
    )
  )
    throw new TypeError("Invalid specialist roster");
  return async ({ input, signal, maxTokens }) => {
    const results: Record<string, string> = Object.create(null);
    let tokens = 0;
    async function call(
      handler: Handler,
      task: string,
      context: Record<string, string>,
    ) {
      signal.throwIfAborted();
      if (tokens >= maxTokens)
        throw new RangeError("Decision budget exhausted");
      const reply = await handler({
        input: task,
        signal,
        maxTokens: maxTokens - tokens,
        results: Object.freeze({ ...context }),
      });
      signal.throwIfAborted();
      const { text, tokens: used } = reply;
      if (
        typeof text !== "string" ||
        !text.trim() ||
        text.length > 16384 ||
        !Number.isSafeInteger(used) ||
        used < 0 ||
        used > maxTokens - tokens
      )
        throw new TypeError("Invalid specialist result");
      tokens += used;
      return text;
    }
    for (let turn = 0; turn <= roster.size; turn++) {
      let next;
      const raw = await call(decide, input, results);
      try {
        next = JSON.parse(raw);
      } catch {
        throw new TypeError("Expected decision JSON");
      }
      if (!next || typeof next !== "object" || Array.isArray(next)) break;
      if (
        Object.keys(next).length === 1 &&
        typeof next.answer === "string" &&
        next.answer.trim()
      )
        return { text: next.answer, tokens };
      const { delegate, input: task } = next;
      if (
        Object.keys(next).length !== 2 ||
        typeof delegate !== "string" ||
        typeof task !== "string" ||
        !task.trim() ||
        Object.hasOwn(results, delegate)
      )
        break;
      const specialist = roster.get(delegate);
      if (!specialist) break;
      results[delegate] = await call(specialist, task, {});
    }
    throw new TypeError("Unsupported decision");
  };
}
