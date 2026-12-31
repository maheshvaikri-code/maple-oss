import assert from "node:assert/strict";
import { chromium, firefox, webkit } from "playwright";
import { start } from "../serve.mjs";

const server = await start(0);
const origin = "http://127.0.0.1:" + server.address().port;
try {
  for (const engine of [chromium, firefox, webkit]) {
    const browser = await engine.launch(engine === chromium ? {channel:"chrome"} : {});
    try {
      const page = await browser.newPage({
        reducedMotion:"reduce", viewport:{width:375,height:812},
      });
      page.setDefaultTimeout(15000);
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      page.on("request", (r) => {
        if (new URL(r.url()).origin !== origin) errors.push("Unexpected network request");
      });
      await page.goto(origin);
      await page.locator("#winner").filter({hasText:"Northstar Supply"}).waitFor();
      await page.locator("#budget").fill("3800");
      await page.locator("#run").focus();
      await page.keyboard.press("Enter");
      await page.locator("#winner").filter({hasText:"No match"}).waitFor();
      await page.locator("#save").click();
      await page.locator("#notice").filter({hasText:"Inputs saved"}).waitFor();
      await page.reload();
      await page.locator("#winner").filter({hasText:"Northstar Supply"}).waitFor();
      await page.locator("#restore").click();
      await page.locator("#notice").filter({hasText:"Inputs restored"}).waitFor();
      assert.equal(await page.locator("#budget").inputValue(),"3800");
      const result = await page.evaluate(async () => {
        const { classifyTicket, Outbox } = await import("/dist/sdk.js");
        const scope = "c".repeat(64);
        const id = crypto.randomUUID();
        await new Outbox(scope).enqueue({id,kind:"summary",input:{values:[1,2]}});
        const entries = await new Outbox(scope).list();
        const prediction = await classifyTicket("I was charged twice", {backend:"wasm"});
        return [entries.length,entries[0].job.id===id,prediction.label];
      });
      assert.deepEqual(result,[1,true,"billing"]);
      assert.deepEqual(errors,[]);
      console.log(engine.name(), "passed comparison, keyboard, restore, IndexedDB and WASM");
    } finally {
      await browser.close();
    }
  }
} finally {
  server.close();
}
