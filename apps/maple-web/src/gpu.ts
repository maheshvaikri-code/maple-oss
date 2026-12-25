// TypeScript 5.9's DOM library lacks WebGPU. Keep this subset local to the worker.
interface Buffer {
  destroy(): void;
  mapAsync(mode: number): Promise<void>;
  getMappedRange(): ArrayBuffer;
}
interface Device {
  destroy(): void;
  createBuffer(descriptor: { size: number; usage: number }): Buffer;
  createShaderModule(descriptor: { code: string }): unknown;
  createComputePipelineAsync(descriptor: {
    layout: "auto";
    compute: { module: unknown; entryPoint: string };
  }): Promise<{ getBindGroupLayout(index: number): unknown }>;
  createBindGroup(descriptor: {
    layout: unknown;
    entries: { binding: number; resource: { buffer: Buffer } }[];
  }): unknown;
  createCommandEncoder(): {
    beginComputePass(): {
      setPipeline(pipeline: unknown): void;
      setBindGroup(index: number, group: unknown): void;
      dispatchWorkgroups(count: number): void;
      end(): void;
    };
    copyBufferToBuffer(
      from: Buffer,
      start: number,
      to: Buffer,
      offset: number,
      size: number,
    ): void;
    finish(): unknown;
  };
  queue: {
    writeBuffer(buffer: Buffer, offset: number, data: Float32Array): void;
    submit(commands: unknown[]): void;
  };
  pushErrorScope(filter: "validation"): void;
  popErrorScope(): Promise<unknown>;
}

interface GPU {
  requestAdapter(): Promise<{ requestDevice(): Promise<Device> } | null>;
}

// WebGPU GPUBufferUsage and GPUMapMode flags.
const MAP_READ = 1,
  COPY_SRC = 4,
  COPY_DST = 8,
  STORAGE = 128;
const READ = 1;
const timeoutMs = 4000;

function pack(weights: number[][], features: number[]) {
  if (
    !Array.isArray(weights) ||
    weights.length < 2 ||
    weights.length > 8 ||
    !Array.isArray(features) ||
    features.length < 1 ||
    features.length > 128
  )
    throw new TypeError("Expected 2–8 rows and 1–128 features");
  const columns = features.length;
  const data = new Float32Array((weights.length + 1) * columns);
  for (let i = 0; i <= weights.length; i++) {
    const row = i === 0 ? features : weights[i - 1];
    if (!Array.isArray(row) || row.length !== columns)
      throw new TypeError("Expected equal row lengths");
    for (let j = 0; j < columns; j++) {
      const value = row[j];
      if (!Number.isFinite(value) || Math.abs(value) > 100)
        throw new TypeError("Expected numbers in [-100, 100]");
      data[i * columns + j] = value;
    }
  }
  return data;
}

// The first row holds the shared feature vector. Each invocation scores one weight row.
const shader = `
@group(0) @binding(0) var<storage, read> values: array<f32>;
@group(0) @binding(1) var<storage, read_write> scores: array<f32>;

@compute @workgroup_size(1)
fn main(@builtin(global_invocation_id) id: vec3<u32>) {
  let columns = arrayLength(&values) / (arrayLength(&scores) + 1u);
  let start = (id.x + 1u) * columns;
  var sum = 0.0;
  for (var j = 0u; j < columns; j++) {
    sum += values[j] * values[start + j];
  }
  scores[id.x] = sum;
}`;

function dispatch(
  device: Device,
  pipeline: Awaited<ReturnType<Device["createComputePipelineAsync"]>>,
  input: Buffer,
  output: Buffer,
  readback: Buffer,
  rows: number,
) {
  const group = device.createBindGroup({
    layout: pipeline.getBindGroupLayout(0),
    entries: [input, output].map((buffer, binding) => ({ binding, resource: { buffer } })),
  });
  const encoder = device.createCommandEncoder();
  const pass = encoder.beginComputePass();
  pass.setPipeline(pipeline);
  pass.setBindGroup(0, group);
  pass.dispatchWorkgroups(rows);
  pass.end();
  encoder.copyBufferToBuffer(output, 0, readback, 0, rows * Float32Array.BYTES_PER_ELEMENT);
  device.queue.submit([encoder.finish()]);
}

/** Compute bounded row dot products in a worker. Reject on GPU failure or timeout. */
export async function gpuScores(weights: number[][], features: number[]): Promise<number[]> {
  const data = pack(weights, features);
  const rows = weights.length;
  const gpu = (globalThis.navigator as Navigator & { gpu?: GPU })?.gpu;
  if (!gpu) throw new Error("WebGPU unavailable");
  let timer: number | undefined;
  let expired = false;
  const deadline = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      expired = true;
      reject(new DOMException("WebGPU timed out", "TimeoutError"));
    }, timeoutMs);
  });
  const wait = <T>(operation: Promise<T>) => Promise.race([operation, deadline]);
  const buffers: Buffer[] = [];
  let device: Device | undefined;
  try {
    const adapter = await wait(gpu.requestAdapter());
    if (!adapter) throw new Error("WebGPU adapter unavailable");
    // requestDevice cannot be cancelled, even when our deadline has passed.
    device = await wait<Device>(
      adapter.requestDevice().then((value) => {
        if (expired) value.destroy();
        return value;
      }),
    );
    const allocate = (size: number, usage: number) => {
      const buffer = device!.createBuffer({ size, usage });
      buffers.push(buffer);
      return buffer;
    };
    const bytes = rows * Float32Array.BYTES_PER_ELEMENT;
    const input = allocate(data.byteLength, STORAGE | COPY_DST);
    const output = allocate(bytes, STORAGE | COPY_SRC);
    const readback = allocate(bytes, MAP_READ | COPY_DST);
    const module = device.createShaderModule({ code: shader });
    const pipeline = await wait(
      device.createComputePipelineAsync({
        layout: "auto",
        compute: { module, entryPoint: "main" },
      }),
    );
    // An invalid submission can leave a zero-filled readback that looks like valid scores.
    device.pushErrorScope("validation");
    device.queue.writeBuffer(input, 0, data);
    dispatch(device, pipeline, input, output, readback, rows);
    const error = await wait(device.popErrorScope());
    if (error) throw new Error("WebGPU dispatch failed", { cause: error });
    await wait(readback.mapAsync(READ));
    return Array.from(new Float32Array(readback.getMappedRange()));
  } finally {
    clearTimeout(timer);
    // destroy() also unmaps readback, after its contents have been copied.
    for (const buffer of buffers) buffer.destroy();
    device?.destroy();
  }
}
