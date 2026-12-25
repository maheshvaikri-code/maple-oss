import { parseRequest } from "./protocol.js";

function guide(question: string): string {
  if (/checkpoint|save|restore|clear/i.test(question))
    return "Save keeps one set of inputs in this browser, including supplier names. Restore loads those inputs. Clear saved removes the checkpoint.";
  if (/privacy|private|data|network|share/i.test(question))
    return "The guide and comparison run in this browser. Connected questions go to the selected gateway service. Delegation stores anonymous comparison data in Core. Use synthetic inputs.";
  if (/approv|policy/i.test(question))
    return "Only offers you mark approved pass the policy check. MAPLE makes a recommendation and cannot grant approval or place orders.";
  if (/deliver|deadline|days|lead time/i.test(question))
    return "Delivery must take no more than the maximum days you set. For equal eligible prices, the faster offer wins.";
  if (/budget|price|cost|cheapest/i.test(question))
    return "An offer at or below your budget passes the cost check. The lowest price wins among approved offers that meet the delivery deadline.";
  return "I can explain budget, approval, delivery, privacy and checkpoints. Try asking how delivery works.";
}

const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;

function comparison(detail: unknown) {
  if (!detail || typeof detail !== "object" || !("id" in detail) || !("request" in detail))
    return;
  const { id, request } = detail;
  if (typeof id !== "string" || !uuid.test(id)) return;
  const { budgetCents, maxDays, offers } = parseRequest(request);
  return {
    id,
    request: {
      budgetCents,
      maxDays,
      offers: offers.map(({ cents, days, approved }) => ({ cents, days, approved })),
    },
  };
}

function node<K extends keyof HTMLElementTagNameMap>(tag: K, key: string, text = "") {
  const el = document.createElement(tag);
  el.dataset.bot = key;
  el.textContent = text;
  if (el instanceof HTMLButtonElement) el.type = "button";
  if (el instanceof HTMLInputElement) {
    el.autocomplete = "off";
    el.spellcheck = false;
  }
  return el;
}

function label(title: string, field: HTMLElement) {
  const el = node("label", "field", title);
  el.append(field);
  return el;
}

class MapleBot extends HTMLElement {
  private lifetime = new AbortController();

  disconnectedCallback() {
    this.lifetime.abort();
    this.replaceChildren();
  }

  connectedCallback() {
    this.lifetime = new AbortController();
    const { signal } = this.lifetime;
    const connected =
      location.hostname === "127.0.0.1" &&
      !!document.querySelector('meta[name="maple-gateway"][content="enabled"]');
    const toggle = node("button", "toggle", "MAPLE Bot");
    const panel = node("div", "panel");
    panel.setAttribute("role", "region");
    panel.setAttribute("aria-label", "MAPLE Bot");
    const heading = node("div", "heading");
    const close = node("button", "close", "×");
    close.setAttribute("aria-label", "Close MAPLE Bot");
    heading.append(node("h2", "title", "MAPLE Bot"), close);
    panel.append(heading);

    const route = node("select", "route");
    const token = node("input", "token");
    token.type = "password";
    token.maxLength = 64;
    const hint = node("p", "hint", "Local guide · Questions stay in this browser.");
    if (connected) {
      route.add(new Option("Local guide", "guide"));
      route.add(new Option("Python Bot", "bot"));
      route.add(new Option("Local Qwen", "model"));
      panel.append(label("Answer source", route), label("Gateway session token", token));
    }
    const question = node("input", "question");
    question.maxLength = 500;
    question.placeholder = "How does approval work?";
    const ask = node("button", "ask", "Ask");
    const row = node("div", "row");
    row.append(label("Question", question), ask);
    const samples = node("div", "samples");
    for (const topic of ["Budget", "Delivery", "Privacy"]) {
      const sample = node("button", "sample", topic);
      sample.onclick = () => {
        question.value = "How does " + topic.toLowerCase() + " work?";
        question.dispatchEvent(new Event("input"));
        question.focus();
      };
      samples.append(sample);
    }
    const answer = node("div", "answer");
    answer.setAttribute("role", "status");
    panel.append(hint, samples, row, answer);

    const confirm = node("input", "confirm");
    confirm.type = "checkbox";
    const consent = node("label", "consent");
    consent.append(
      confirm,
      "Send the run ID, budget, deadline and each offer’s price, days and approval flag to Core for storage. Supplier names stay here.",
    );
    const ready = node("p", "ready");
    const submit = node("button", "submit", "Send comparison");
    const receipt = node("input", "receipt");
    receipt.maxLength = 256;
    const status = node("button", "status", "Check status");
    const lookup = node("div", "row");
    lookup.append(label("Core receipt", receipt), status);
    const result = node("div", "result");
    result.setAttribute("role", "status");
    if (connected)
      panel.append(
        node("h3", "core", "Delegate a comparison"),
        ready,
        consent,
        submit,
        lookup,
        result,
      );
    const cancel = node("button", "cancel", "Cancel waiting");
    panel.append(cancel);
    this.replaceChildren(toggle, panel);

    let snapshot: ReturnType<typeof comparison>;
    let active: { controller: AbortController; output: HTMLElement } | undefined;
    function refresh() {
      confirm.disabled = !snapshot;
      submit.disabled = !snapshot || !confirm.checked || !!active;
      status.disabled = ask.disabled = !!active;
      cancel.hidden = !active;
    }
    function stop(output?: HTMLElement) {
      if (!active || (output && output !== active.output)) return;
      active.controller.abort();
      active.output.textContent = "Stopped waiting. Work already sent may still finish.";
      active = undefined;
      refresh();
    }
    function show(open: boolean) {
      panel.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      if (!open) stop();
      (open ? question : toggle).focus({ preventScroll: true });
      if (open) question.scrollIntoView({ block: "nearest" });
    }
    panel.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
    toggle.setAttribute("aria-label", "MAPLE Bot");
    toggle.onclick = () => show(panel.hidden);
    close.onclick = () => show(false);
    this.onkeydown = (event) => {
      if (event.key === "Escape" && !panel.hidden) show(false);
    };
    cancel.onclick = () => {
      const target = active?.output === answer ? question : receipt;
      stop();
      target.focus();
    };
    signal.addEventListener("abort", () => stop());
    window.addEventListener(
      "pagehide",
      () => {
        stop();
        token.value = question.value = receipt.value = "";
        answer.textContent = result.textContent = "";
        confirm.checked = false;
        refresh();
      },
      { signal },
    );

    function updateComparison(event?: Event) {
      stop(result);
      snapshot = undefined;
      confirm.checked = false;
      result.textContent = "";
      ready.textContent = "Run a comparison first, or paste a previous receipt below.";
      try {
        if (event instanceof CustomEvent) snapshot = comparison(event.detail);
        if (snapshot)
          ready.textContent = "Use synthetic inputs only. Save your receipt to check later.";
      } catch {
        ready.textContent = "Invalid inputs. Run a new comparison.";
      }
      refresh();
    }
    updateComparison();
    if (connected) window.addEventListener("maple:comparison", updateComparison, { signal });
    confirm.onchange = refresh;
    receipt.oninput = () => {
      stop(result);
      result.textContent = "";
    };
    token.oninput = () => stop();
    question.oninput = () => {
      stop(answer);
      answer.textContent = "";
    };
    route.onchange = () => {
      stop(answer);
      answer.textContent = "";
      hint.textContent =
        route.value === "guide"
          ? "Local guide · Questions stay in this browser."
          : "Ask sends your question through the local gateway. Verify answers independently.";
    };

    async function send(action: "ask" | "submit" | "status", body: object) {
      if (!connected || active) return;
      const output = action === "ask" ? answer : result;
      if (!/^[a-f0-9]{64}$/.test(token.value)) {
        output.textContent = "Enter the 64-character gateway session token.";
        token.focus();
        return;
      }
      const payload = JSON.stringify(body);
      if (payload.includes(token.value)) {
        output.textContent = "Keep your token in the session field only.";
        return;
      }
      const controller = new AbortController();
      active = { controller, output };
      output.after(cancel);
      refresh();
      output.textContent = "Waiting for the local gateway…";
      cancel.focus();
      const timer = setTimeout(() => controller.abort(), 60000);
      try {
        const response = await fetch(new URL("/api/" + action, location.origin), {
          method: "POST",
          mode: "same-origin",
          redirect: "error",
          credentials: "omit",
          cache: "no-store",
          signal: controller.signal,
          headers: {
            "Content-Type": "application/json",
            Authorization: "Bearer " + token.value,
          },
          body: payload,
        });
        if (!response.ok) throw new Error("Gateway rejected request");
        const data: unknown = await response.json();
        if (active?.controller !== controller) return;
        if (
          !data ||
          typeof data !== "object" ||
          controller.signal.aborted ||
          JSON.stringify(data).includes(token.value)
        )
          throw new Error("Invalid response");
        if (
          action === "ask" &&
          "answer" in data &&
          typeof data.answer === "string" &&
          data.answer.trim() &&
          data.answer.length <= 16384
        ) {
          output.textContent = data.answer;
        } else if (
          action === "submit" &&
          "receipt" in data &&
          typeof data.receipt === "string" &&
          uuid.test(data.receipt)
        ) {
          receipt.value = data.receipt;
          confirm.checked = false;
          output.textContent = "Submitted. Copy your receipt before leaving this page.";
        } else if (
          action === "status" &&
          "status" in data &&
          typeof data.status === "string" &&
          ["queued", "running", "succeeded", "failed", "cancelled"].includes(data.status) &&
          "winner" in data
        ) {
          const index = data.winner;
          if (index !== null && data.status !== "succeeded") throw new Error("Invalid winner");
          if (
            index !== null &&
            !(typeof index === "number" && Number.isInteger(index) && index >= 0 && index < 32)
          )
            throw new Error("Invalid offer");
          output.textContent =
            data.status +
            (index === null
              ? data.status === "succeeded"
                ? " · No match"
                : ""
              : " · Offer " + (index + 1) + " (index " + index + ")") +
            " · Advisory only.";
        } else throw new Error("Unexpected gateway response");
      } catch {
        if (active?.controller === controller)
          output.textContent =
            "Request failed. Check the gateway, token and inputs, then try again.";
      } finally {
        clearTimeout(timer);
        if (active?.controller === controller) {
          const restore = document.activeElement === cancel;
          active = undefined;
          refresh();
          if (restore) (action === "ask" ? ask : status).focus();
        }
      }
    }
    ask.onclick = () => {
      const text = question.value.trim();
      if (!text) {
        answer.textContent = "Enter a question or choose a topic.";
        question.focus();
      } else if (route.value === "bot" || route.value === "model") {
        void send("ask", { route: route.value, question: text });
      } else answer.textContent = guide(text);
    };
    question.onkeydown = (event) => {
      if (event.key === "Enter" && !event.isComposing) ask.click();
    };
    submit.onclick = () => {
      if (snapshot && confirm.checked) void send("submit", snapshot);
    };
    status.onclick = () => {
      if (receipt.value.trim()) void send("status", { receipt: receipt.value.trim() });
      else result.textContent = "Paste a receipt to check status.";
    };
  }
}

if (!customElements.get("maple-bot")) customElements.define("maple-bot", MapleBot);

/** Install once on any page that includes the widget stylesheet. */
export function mountAssistant(): void {
  if (!document.querySelector("maple-bot"))
    document.body.append(document.createElement("maple-bot"));
}
