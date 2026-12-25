/** All monetary values are integer US cents. No operation places an order. */
export const roles = Object.freeze(["cost", "delivery", "policy"] as const);
export type Role = (typeof roles)[number];
export interface Offer {
  name: string;
  cents: number;
  days: number;
  approved: boolean;
}
export interface Request {
  offers: Offer[];
  budgetCents: number;
  maxDays: number;
}
export interface Address {
  name: string;
  domain: string;
}
export interface Envelope<T> {
  header: {
    messageId: string;
    timestamp: string;
    sender: string;
    receiver: string;
    priority: "MEDIUM";
    messageType: "TASK_REQUEST" | "TASK_RESULT";
  };
  payload: {
    subject: string;
    body: string;
    packet: { contextId: string; version: 1; data: T };
  };
  metadata: {
    mailbox: {
      profile: "maple.mailbox/0.1";
      from: Address;
      to: Address;
      inReplyTo?: { origin: string; messageId: string };
    };
    correlationId?: string;
  };
}
export interface Check {
  role: Role;
  passed: boolean[];
  durationMs: number;
  task: Envelope<Request>;
  result: Envelope<boolean[]>;
}
export interface Run {
  id: string;
  startedMs: number;
  durationMs: number;
  checks: Check[];
  winner: number | null;
}
export interface Options {
  signal?: AbortSignal;
  timeoutMs?: number;
  onCheck?: (role: Role, passed: readonly boolean[]) => void;
}
