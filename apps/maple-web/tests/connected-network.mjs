import assert from "node:assert/strict";

// Exercise the portable exports in the actual origin. Only the fixed synthetic
// billing probe may cross the test host's optional local model bridge.
export async function adapters(page) {
  const live = process.env.MAPLE_TEST_NETWORK_QWEN === "1";
  const prompt =
    "Classify a duplicate invoice as billing or access. Reply with one word. /no_think";
  if (live) {
    let used = false;
    await page.exposeFunction("probeModel", async (body) => {
      assert.equal(used, false);
      used = true;
      assert.deepEqual(body, {
        model: "qwen3-8b",
        messages: [{ role: "user", content: prompt }],
        max_tokens: 512,
      });
      const response = await fetch(
        "http://127.0.0.1:6930/v1/chat/completions",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...body, stream: false }),
          redirect: "error",
          signal: AbortSignal.timeout(25000),
        },
      );
      assert.equal(response.status, 200);
      const data = await response.json();
      // SnapLLM returns an empty reasoning envelope even in no-think mode.
      // Strip only that exact empty prefix. The one-word assertion stays strict.
      const message = data.choices[0].message;
      message.content = message.content.replace(/^<think>\s*<\/think>\s*/, "");
      return data;
    });
  }
  const report = await page.evaluate(
    async ({ prompt, live }) => {
      const {
        peer,
        receiptBytes,
        supervisor,
        reviewCard,
        runNetwork,
        complete,
        readTool,
      } = await import("./networks.js");
      const graph = {
        version: 1,
        name: "office",
        timeoutMs: 30000,
        maxSteps: 1,
        maxTokens: 1024,
        nodes: [{ id: "lead", capability: "lead", after: [] }],
        output: "lead",
      };
      const keys = await crypto.subtle.generateKey("Ed25519", false, [
        "sign",
        "verify",
      ]);
      let approvals = 0;
      const partner = peer(
        {
          address: "catalog#partner.example",
          capability: "lookup",
          key: keys.publicKey,
        },
        async (req) => {
          if (req.input !== "billing") return false;
          approvals++;
          return true;
        },
        async (req) => ({
          text: "returns",
          signature: await crypto.subtle.sign(
            "Ed25519",
            keys.privateKey,
            receiptBytes(req, "returns"),
          ),
        }),
      );
      const methods = [];
      const send = async (request) => {
        const { id, method } = request;
        methods.push(method);
        if (!id) return;
        const result =
          id === 1
            ? {
                protocolVersion: "2025-06-18",
                capabilities: { tools: {} },
                serverInfo: { name: "synthetic", version: "1" },
              }
            : id === 2
              ? {
                  tools: [
                    {
                      name: "lookup",
                      annotations: { readOnlyHint: true },
                      inputSchema: {
                        type: "object",
                        properties: { id: { type: "string" } },
                        required: ["id"],
                        additionalProperties: false,
                      },
                    },
                  ],
                }
              : { content: [{ type: "text", text: "Review invoice" }] };
        return { jsonrpc: "2.0", id, result };
      };
      const transport = async (body) =>
        live
          ? window.probeModel(body)
          : {
              choices: [
                {
                  message: { role: "assistant", content: "billing" },
                  finish_reason: "stop",
                },
              ],
              usage: {
                prompt_tokens: 2,
                completion_tokens: 1,
                total_tokens: 3,
              },
            };
      const decide = async ({ results, signal }) => {
        if (!results.partner) {
          const reply = await complete(
            prompt,
            "qwen3-8b",
            512,
            transport,
            signal,
          );
          if (!/^billing[.!]?$/i.test(reply.text.trim()))
            throw new Error("Unexpected model classification");
          return {
            text: JSON.stringify({ delegate: "partner", input: "billing" }),
            tokens: reply.tokens,
          };
        }
        return {
          text: JSON.stringify(
            results.tool
              ? { answer: results.tool }
              : { delegate: "tool", input: results.partner },
          ),
          tokens: 0,
        };
      };
      const tool = async ({ input, signal }) => ({
        text: await readTool(
          "lookup",
          { id: input },
          send,
          async (name, args) => {
            if (name !== "lookup" || args.id !== "returns") return false;
            approvals++;
            return true;
          },
          signal,
        ),
        tokens: 0,
      });
      const lead = supervisor(
        decide,
        new Map([
          ["partner", partner],
          ["tool", tool],
        ]),
      );
      const run = await runNetwork(graph, "Demo", new Map([["lead", lead]]));
      const card = reviewCard({
        title: run.output,
        body: "<img src=bad>",
        items: ["Check invoice"],
      });
      let rejected = false;
      try {
        reviewCard({ title: "z", body: "z", url: "https://example.invalid" });
      } catch {
        rejected = true;
      }
      return {
        methods,
        approvals,
        run,
        inert:
          !card.querySelector("img") &&
          card.textContent.includes("<img") &&
          rejected,
      };
    },
    { prompt, live },
  );
  assert.deepEqual(report.methods, [
    "initialize",
    "notifications/initialized",
    "tools/list",
    "tools/call",
  ]);
  assert.equal(report.run.output, "Review invoice");
  assert.equal(report.approvals, 2);
  assert.equal(report.inert, true);
  console.log(
    "Browser supervisor passed:",
    live ? "host-bridged local Qwen" : "fixture inference",
    report.run.tokens,
    "tokens, signed peer fixture, approved MCP fixture, inert review card.",
  );
}
