import { readTask, resultFor } from "./protocol.js";
import type { Envelope } from "./types.js";

/** Validate the assignment inside the worker before computing any verdicts. */
export function evaluate(value: unknown): Envelope<boolean[]> {
  if (
    !value ||
    typeof value !== "object" ||
    !("role" in value) ||
    !("task" in value) ||
    Object.keys(value).length !== 2
  )
    throw new TypeError("Invalid assignment");
  const { role } = value;
  if (role !== "cost" && role !== "delivery" && role !== "policy") {
    throw new TypeError("Invalid worker role");
  }
  const task = readTask(role, value.task);
  const { offers, budgetCents, maxDays } = task.payload.packet.data;
  return resultFor(
    task,
    offers.map((offer) => {
      switch (role) {
        case "cost":
          return offer.cents <= budgetCents;
        case "delivery":
          return offer.days <= maxDays;
        case "policy":
          return offer.approved;
      }
    }),
  );
}
