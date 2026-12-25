import assert from "node:assert/strict";
import test from "node:test";
import { validateForm } from "../dist/forms.js";

const select = {
  id: "category",
  label: "Category",
  type: "select",
  options: ["Billing", "Access"],
};
const text = { id: "details", label: "Details", type: "text", maxLength: 256 };
const form = {
  title: "Review request",
  fields: [select, text],
  submit: "Review",
};

test("forms reject extra properties, unsafe strings and ambiguous identifiers", () => {
  for (const schema of [
    null,
    [],
    "form",
    { ...form, action: "/post" },
    { ...form, title: "  " },
    { ...form, submit: "<a>" },
    { ...form, title: "https://example.com" },
    Object.create(form),
    { ...form, fields: [text, text] },
  ]) {
    assert.throws(() => validateForm(schema), TypeError);
  }
  for (const field of [
    null,
    { ...text, type: "password" },
    { ...text, onclick: "run" },
    { ...select, maxLength: 1 },
    { ...text, options: [] },
    ...["", "a".repeat(33), "a.b", "__proto__", "constructor", "bad id"].map(
      (id) => ({ ...text, id }),
    ),
    ...["<img>", "First\nLast", "javascript:alert(1)", "x".repeat(129)].map(
      (label) => ({ ...text, label }),
    ),
  ])
    assert.throws(() => validateForm({ ...form, fields: [field] }), TypeError);
});

test("forms bound every collection and text length", () => {
  const fields = Array.from({ length: 8 }, (_, i) => ({
    ...text,
    id: "field_" + i,
    maxLength: 1,
  }));
  const options = Array.from({ length: 16 }, (_, i) => "choice " + i);
  validateForm({ ...form, fields });
  validateForm({ ...form, fields: [{ ...select, options }] });
  for (const values of [
    [],
    new Array(1),
    [...fields, select],
    ...[0, -1, 1.5, 257, "8", NaN, Infinity].map((maxLength) => [
      { ...text, maxLength },
    ]),
    ...[
      [],
      null,
      "yes",
      [1],
      [" "],
      ["same", "same"],
      ["<script>"],
      new Array(1),
      [...options, "extra"],
    ].map((options) => [{ ...select, options }]),
  ])
    assert.throws(() => validateForm({ ...form, fields: values }), TypeError);
});

test("validated schema is independent of subsequent edits to the proposal", () => {
  const source = structuredClone(form);
  const validated = validateForm(source);
  source.fields[0].options.push("Unexpected");
  source.fields[1].maxLength++;
  assert.deepEqual(validated, form);
});
