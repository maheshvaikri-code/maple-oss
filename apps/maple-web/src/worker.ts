import { evaluate } from "./checks.js";

self.onmessage = (event: MessageEvent<unknown>) => {
  self.postMessage(evaluate(event.data));
};
