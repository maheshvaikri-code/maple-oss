// Run against the generated declarations, as an embedding application would.
import type { signIn } from "../dist/fleet.js";

declare const client: Awaited<ReturnType<typeof signIn>>;
declare const id: string, digest: string, key: string;
client.branch(id, digest, 1, {}, key);
client.branch(id, digest, 0, {topic: "access", units: 3}, key);
// @ts-expect-error Branch edits must revalidate the entire input.
client.branch(id, digest, 0, {units: 3}, key);
