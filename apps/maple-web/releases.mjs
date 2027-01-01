#!/usr/bin/env node
// Trusted local operator and parent directories. The incoming site is untrusted.
import { createHash } from "node:crypto";
import { constants } from "node:fs";
import { lstat, mkdir, open, realpath, rename, rm, writeFile } from "node:fs/promises";
import { join, resolve, sep } from "node:path";
import { parseArgs } from "node:util";
import { serve, snapshot } from "./deploy.mjs";

const usage =
  "node releases.mjs (install STORE SITE | upgrade STORE SITE | rollback STORE | serve STORE [--port PORT]) --public PUBLIC_PEM";
const digest = (data) => createHash("sha256").update(data).digest("hex");
const releaseId = (files) => digest(files.get("integrity.json"));
const isId = (id) => typeof id === "string" && /^[a-f0-9]{64}$/.test(id);

async function readSmall(path, limit) {
  const file = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
  try {
    const info = await file.stat();
    if (!info.isFile() || !info.size || info.size > limit || info.nlink !== 1)
      throw new Error("Expected a bounded regular file without links");
    const buffer = Buffer.alloc(info.size + 1);
    if ((await file.read(buffer)).bytesRead !== info.size)
      throw new Error("File changed during read");
    return buffer.subarray(0, info.size);
  } finally {
    await file.close();
  }
}

async function selection(store, signer) {
  const raw = await readSmall(join(store, "selection.json"), 512);
  const state = JSON.parse(raw);
  const { current, previous } = state;
  if (
    !isId(current) || (previous !== null && !isId(previous)) ||
    current === previous || !raw.equals(Buffer.from(JSON.stringify({ signer, current, previous })))
  )
    throw new Error("Invalid selection or signer mismatch");
  return state;
}

async function verified(dir, pin, expected) {
  if (!(await lstat(dir)).isDirectory()) throw new Error("Expected a real site directory");
  const files = await snapshot(dir, pin);
  if (expected && releaseId(files) !== expected)
    throw new Error("Release does not match selected manifest");
  return files;
}

async function retain(store, lock, files, pin) {
  const id = releaseId(files);
  const target = join(store, id);
  const existing = await lstat(target).catch((error) => {
    if (error.code !== "ENOENT") throw error;
  });
  if (existing) {
    await verified(target, pin, id);
    return id;
  }
  // Copy only verified bytes. Never reopen paths supplied by the incoming site.
  const stage = join(lock, id);
  await mkdir(stage, { mode: 0o700 });
  for (const [name, data] of files)
    await writeFile(join(stage, name), data, { flag: "wx", mode: 0o400, flush: true });
  await verified(stage, pin, id);
  await rename(stage, target);
  return id;
}

async function main([command, ...args]) {
  if (command === "--help") return console.log(usage);
  const options = { public: { type: "string", multiple: true } };
  if (command === "serve") options.port = { type: "string", multiple: true };
  const { positionals, values } = parseArgs({ args, options, allowPositionals: true });
  const incoming = command === "install" || command === "upgrade";
  if (
    (!incoming && command !== "rollback" && command !== "serve") ||
    positionals.length !== (incoming ? 2 : 1) ||
    positionals.some((p) => !p.trim()) || values.public?.length !== 1 ||
    !values.public[0].trim() || values.port?.length > 1
  )
    throw new Error(usage);
  const port = values.port?.[0] ?? "4185";
  if (!/^\d{1,5}$/.test(port) || Number(port) > 65535)
    throw new Error("Expected port 0–65535");
  const [store, site] = positionals.map((p) => resolve(p));
  const pin = resolve(values.public[0]);
  const signer = digest(await readSmall(pin, 65536));
  const candidate = incoming ? await verified(site, pin) : null;
  if (command === "install") await mkdir(store, { mode: 0o700 });
  const info = await lstat(store);
  if (!info.isDirectory() || info.uid !== process.getuid() || (info.mode & 0o077))
    throw new Error("Expected private operator-owned release directory");
  if ((await realpath(pin)).startsWith((await realpath(store)) + sep))
    throw new Error("Keep the trusted pin outside the store");

  if (command === "serve") {
    const { current } = await selection(store, signer);
    return serve(await verified(join(store, current), pin, current), Number(port));
  }

  // Writers serialize. A reader sees a whole old or new selection and retained assets.
  const lock = join(store, ".lock");
  await mkdir(lock, { mode: 0o700 });
  try {
    const prior = command === "install" ? null : await selection(store, signer);
    const previous = prior?.current ?? null;
    let current;
    if (candidate) {
      if (previous) await verified(join(store, previous), pin, previous);
      current = await retain(store, lock, candidate, pin);
      if (current === previous) throw new Error("Release already active");
    } else {
      current = prior.previous;
      if (!current) throw new Error("No previous release");
      await verified(join(store, current), pin, current);
    }
    const next = join(lock, "selection.json");
    const data = JSON.stringify({ signer, current, previous });
    await writeFile(next, data, { flag: "wx", mode: 0o600, flush: true });
    await rename(next, join(store, "selection.json"));
    console.log(data);
  } finally {
    await rm(lock, { recursive: true });
  }
}

try {
  await main(process.argv.slice(2));
} catch (error) {
  console.error(error instanceof SyntaxError ? "Invalid release selection" : error.message);
  process.exitCode = 1;
}
