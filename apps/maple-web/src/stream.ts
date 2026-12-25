const maxBytes = 1 << 20;
const maxLineBytes = 32768;
const maxEvents = 4096;
const maxText = 16384;

function check(ok: unknown): asserts ok {
  if (!ok) throw new TypeError("Invalid chat stream");
}
function record(value: unknown) {
  check(value && typeof value === "object" && !Array.isArray(value));
  return value as Record<string, unknown>;
}
function usage(value: unknown, limit: number) {
  const {
    prompt_tokens: p,
    completion_tokens: c,
    total_tokens: t,
  } = record(value);
  check(
    typeof p === "number" &&
      Number.isSafeInteger(p) &&
      p >= 0 &&
      typeof c === "number" &&
      Number.isSafeInteger(c) &&
      c > 0 &&
      t === p + c &&
      t <= limit,
  );
  return t;
}

// Delay the first visible text until an optional Qwen reasoning block
// has been ruled out or closed. Only plain advisory text is supported.
function visibleText(onText: (delta: string) => void) {
  let prefix = "";
  const open = "<think>";
  const close = "</think>";
  let phase: "initial" | "hidden" | "visible" = "initial";
  let text = "";
  return {
    append(part: string) {
      if (!text) {
        part = (prefix + part).trimStart();
        prefix = "";
        if (phase === "initial" && open.startsWith(part) && part !== open) {
          prefix = part;
          return;
        }
        if (phase === "initial" && part.startsWith(open)) {
          phase = "hidden";
          part = part.slice(open.length);
        }
        if (phase === "hidden") {
          const end = part.indexOf(close);
          check(!part.includes(open));
          if (end < 0) {
            // Keep enough suffix to recognize a split closing delimiter.
            prefix = part.slice(1 - close.length);
            return;
          }
          part = part.slice(end + close.length).trimStart();
          phase = "visible";
        }
      }
      if (!part) return;
      check(!part.includes("<") && text.length + part.length <= maxText);
      text += part;
      onText(part);
    },
    result() {
      check(text.trim() && phase !== "hidden" && !prefix);
      return text;
    },
  };
}

function chat(model: string, limit: number, onText: (delta: string) => void) {
  let id: string | undefined;
  let stopped = false;
  let tokens = 0;
  let done = false;
  const output = visibleText(onText);
  return {
    accept(data: string) {
      check(!done);
      if (data === "[DONE]") {
        check(stopped && tokens);
        done = true;
        return;
      }
      let value: unknown;
      try {
        value = JSON.parse(data);
      } catch {
        throw new TypeError("Malformed chat event");
      }
      const frame = record(value);
      check(
        !("error" in frame) &&
          frame.object === "chat.completion.chunk" &&
          frame.model === model &&
          typeof frame.id === "string" &&
          frame.id.trim() &&
          frame.id.length <= 128,
      );
      id ??= frame.id;
      const choices = frame.choices;
      check(frame.id === id && Array.isArray(choices));
      if (stopped) {
        check(!tokens && choices.length === 0);
        tokens = usage(frame.usage, limit);
        return;
      }
      check(choices.length === 1);
      const choice = record(choices[0]);
      const delta = record(choice.delta);
      check(
        choice.index === 0 &&
          (choice.finish_reason === null || choice.finish_reason === "stop") &&
          Object.keys(delta).every(
            (key) => key === "role" || key === "content",
          ) &&
          (delta.role === undefined || delta.role === "assistant") &&
          (delta.content == null || typeof delta.content === "string"),
      );
      stopped = choice.finish_reason === "stop";
      if (frame.usage != null) {
        check(stopped);
        tokens = usage(frame.usage, limit);
      }
      if (delta.content) output.append(delta.content);
    },
    result() {
      check(done);
      return { text: output.result(), tokens };
    },
  };
}

/**
 * Consume one local OpenAI chat stream (one data line per event).
 * Limit includes prompt tokens, 1..16384. Render provisional deltas as text
 * only and clear them on rejection. Caller supplies the deadline via signal.
 * Invalid streams reject with TypeError. See tests/stream.test.mjs.
 */
export async function streamChat(
  body: ReadableStream<Uint8Array>,
  model: string,
  limit: number,
  onText: (delta: string) => void,
  signal: AbortSignal,
): Promise<{ text: string; tokens: number }> {
  const reader = body.getReader();
  const cancel = () => {
    void reader.cancel().catch(() => {
      /* Preserve the primary failure if the source has already failed. */
    });
  };
  signal.addEventListener("abort", cancel, { once: true });
  try {
    signal.throwIfAborted();
    check(
      typeof model === "string" &&
        /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(model) &&
        Number.isInteger(limit) &&
        limit >= 1 &&
        limit <= 16384,
    );
    const stream = chat(model, limit, onText);
    const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
    const line = new Uint8Array(maxLineBytes);
    let length = 0,
      bytes = 0,
      events = 0;
    let data: string | undefined;
    for (;;) {
      const chunk = await reader.read();
      signal.throwIfAborted();
      if (chunk.done) break;
      bytes += chunk.value.byteLength;
      check(bytes <= maxBytes);
      for (const byte of chunk.value) {
        if (byte !== 10) {
          check(length < line.length);
          line[length++] = byte;
          continue;
        }
        const field = decoder
          .decode(line.subarray(0, length))
          .replace(/\r$/, "");
        length = 0;
        if (field === "") {
          if (data !== undefined) {
            stream.accept(data);
            signal.throwIfAborted();
            data = undefined;
          }
        } else if (!field.startsWith(":")) {
          check(
            !field.includes("\r") &&
              field.startsWith("data:") &&
              data === undefined &&
              ++events <= maxEvents,
          );
          data = field.slice(5).trim();
        }
      }
    }
    check(!length && data === undefined);
    return stream.result();
  } catch (error) {
    cancel();
    throw error;
  } finally {
    signal.removeEventListener("abort", cancel);
    reader.releaseLock();
  }
}
