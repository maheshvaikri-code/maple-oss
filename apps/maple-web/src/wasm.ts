/*
(module
  (memory (export "memory") 1 1)
  (func (export "dot") (param $row i32) (param $bytes i32) (result f64)
    (local $sum f64)
    (loop $next
      local.get $sum
      local.get $bytes
      i32.const 8
      i32.sub
      local.tee $bytes
      f64.load
      local.get $row
      local.get $bytes
      i32.add
      f64.load
      f64.mul
      f64.add
      local.set $sum
      local.get $bytes
      br_if $next)
    local.get $sum))
*/
// prettier-ignore
const kernel = new Uint8Array([
  0,97,115,109,1,0,0,0,
  1,7,1,96,2,127,127,1,124,
  3,2,1,0,
  5,4,1,1,1,1,
  7,16,2,6,109,101,109,111,114,121,2,0,3,100,111,116,0,0,
  10,39,1,37,1,1,124,3,64,32,2,32,1,65,8,107,34,1,43,3,0,
  32,0,32,1,106,43,3,0,162,160,33,2,32,1,13,0,11,32,2,11,
]);

/** Return one dot product per row using a private, fixed-size WebAssembly memory. */
export async function wasmScores(weights: number[][], features: number[]): Promise<number[]> {
  const rows = Array.isArray(weights) ? weights.length : 0;
  const columns = Array.isArray(features) ? features.length : 0;
  if (!Number.isInteger(rows) || rows < 2 || rows > 8)
    throw new RangeError("Expected 2 to 8 weight rows.");
  if (!Number.isInteger(columns) || columns < 1 || columns > 128)
    throw new RangeError("Expected 1 to 128 features.");

  // Snapshot validated inputs before yielding. The kernel reads features at byte zero.
  const stride = columns * Float64Array.BYTES_PER_ELEMENT;
  const data = new DataView(new ArrayBuffer((rows + 1) * stride));
  for (let r = 0; r <= rows; r++) {
    const row = r === 0 ? features : weights[r - 1];
    if (!Array.isArray(row) || row.length !== columns)
      throw new RangeError("Each weight row must match the feature count.");
    for (let i = 0; i < columns; i++) {
      const value = row[i];
      if (!Number.isFinite(value) || Math.abs(value) > 100)
        throw new RangeError("Expected finite values between -100 and 100.");
      data.setFloat64(r * stride + i * Float64Array.BYTES_PER_ELEMENT, value, true);
    }
  }

  const { instance } = await WebAssembly.instantiate(kernel);
  const { memory, dot } = instance.exports;
  if (!(memory instanceof WebAssembly.Memory) || typeof dot !== "function")
    throw new Error("Missing WebAssembly kernel exports.");
  new Uint8Array(memory.buffer).set(new Uint8Array(data.buffer));
  return Array.from({ length: rows }, (_, i) => dot((i + 1) * stride, stride));
}
