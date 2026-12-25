import type { Handler } from "./network.js";

type Target = Readonly<{ address: string; capability: string; key: CryptoKey }>;
type Request = Readonly<{
  id: string;
  address: string;
  capability: string;
  input: string;
}>;
type Receipt = { text: string; signature: ArrayBuffer };

/** Both sides sign/verify these exact UTF-8 bytes. Never accept the pin from the response. */
export function receiptBytes(req: Request, text: string) {
  return new TextEncoder().encode(
    JSON.stringify([
      "maple.web.receipt/1",
      req.id,
      req.address,
      req.capability,
      req.input,
      text,
    ]),
  );
}

/** Private application adapter. The host owns authentication, channel and consent UI. */
export function peer(
  { address, capability, key }: Target,
  approve: (request: Request, signal: AbortSignal) => Promise<boolean>,
  send: (request: Request, signal: AbortSignal) => Promise<Receipt>,
): Handler {
  if (
    typeof address !== "string" ||
    address.length > 302 ||
    !/^[a-z][a-z0-9._-]{0,47}#[a-z0-9.-]+$/.test(address) ||
    typeof capability !== "string" ||
    !/^[a-z][a-z0-9-]{0,63}$/.test(capability) ||
    key.type !== "public" ||
    key.algorithm.name !== "Ed25519" ||
    !key.usages.includes("verify")
  )
    throw new TypeError("Invalid peer pin");
  const domain = address.split("#")[1],
    labels = domain.split(".");
  if (
    domain.length > 253 ||
    labels.length < 2 ||
    labels.some(
      (label) => !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label),
    )
  )
    throw new TypeError("Invalid domain");
  return async ({ input, signal }) => {
    signal.throwIfAborted();
    const req = Object.freeze({
      id: crypto.randomUUID(),
      address,
      capability,
      input,
    });
    const end = performance.now() + 30000;
    if ((await approve(req, signal)) !== true || performance.now() >= end)
      throw new Error("Peer consent missing or expired");
    signal.throwIfAborted();
    const { text, signature } = await send(req, signal);
    signal.throwIfAborted();
    if (
      typeof text !== "string" ||
      text.length > 16384 ||
      !text.trim() ||
      !(signature instanceof ArrayBuffer) ||
      signature.byteLength !== 64 ||
      !(await crypto.subtle.verify(
        "Ed25519",
        key,
        signature,
        receiptBytes(req, text),
      ))
    )
      throw new Error("Invalid peer receipt");
    signal.throwIfAborted();
    return { text, tokens: 0 };
  };
}
