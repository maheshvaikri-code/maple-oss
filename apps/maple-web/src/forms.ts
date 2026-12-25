type Field = { id: string; label: string } & (
  { type: "select"; options: string[] } | { type: "text"; maxLength: number }
);

function invalid(): never {
  throw new TypeError("Invalid review form");
}

function record(value: unknown, keys: string[]): Record<string, unknown> {
  if (
    !value ||
    typeof value !== "object" ||
    Object.getPrototypeOf(value) !== Object.prototype ||
    Reflect.ownKeys(value).length !== keys.length ||
    !keys.every((key) => Object.hasOwn(value, key))
  )
    invalid();
  return value as Record<string, unknown>;
}

function list(value: unknown, max: number): unknown[] {
  if (
    !Array.isArray(value) ||
    !value.length ||
    value.length > max ||
    Reflect.ownKeys(value).length !== value.length + 1
  )
    invalid();
  return Array.from(value);
}

function plain(value: unknown, max: number): string {
  if (
    typeof value !== "string" ||
    !value.trim() ||
    value.length > max ||
    value !== value.trim() ||
    !/^[\p{L}\p{M}\p{N} ,!?()'’&_-]+$/u.test(value)
  )
    invalid();
  return value;
}

function parseField(value: unknown): Field {
  const select =
    value !== null &&
    typeof value === "object" &&
    "type" in value &&
    value.type === "select";
  const field = record(value, [
    "id",
    "label",
    "type",
    select ? "options" : "maxLength",
  ]);
  const { id, maxLength } = field;
  if (
    typeof id !== "string" ||
    !/^[a-z][a-z0-9_-]{0,31}$/.test(id) ||
    id === "constructor"
  )
    invalid();
  const label = plain(field.label, 128);
  if (select) {
    const options = list(field.options, 16).map((option) => plain(option, 64));
    if (new Set(options).size !== options.length) invalid();
    return { id, label, type: "select", options };
  }
  if (
    field.type !== "text" ||
    typeof maxLength !== "number" ||
    !Number.isInteger(maxLength) ||
    maxLength < 1 ||
    maxLength > 256
  )
    invalid();
  return { id, label, type: "text", maxLength };
}

/** Parse a closed JSON proposal into an independent, bounded form definition. */
export function validateForm(schema: unknown) {
  const form = record(schema, ["title", "fields", "submit"]);
  const fields = list(form.fields, 8).map(parseField);
  if (new Set(fields.map((field) => field.id)).size !== fields.length)
    invalid();
  return {
    title: plain(form.title, 128),
    fields,
    submit: plain(form.submit, 64),
  };
}

function makeControl(field: Field) {
  if (field.type === "text") {
    const input = document.createElement("input");
    input.maxLength = field.maxLength;
    return input;
  }
  const select = document.createElement("select");
  select.add(new Option("Choose an option", ""));
  for (const value of field.options) select.add(new Option(value, value));
  return select;
}

let formNumber = 0;

/** Render an inert proposal. Only the caller can handle a valid, one-time submission. */
export function reviewForm(
  schema: unknown,
  submit: (data: Readonly<Record<string, string>>) => void,
): HTMLFormElement {
  const proposal = validateForm(schema);
  const form = document.createElement("form");
  form.method = "dialog";
  form.autocomplete = "off";
  form.noValidate = true;
  form.setAttribute("aria-label", proposal.title);
  const group = document.createElement("fieldset");
  const legend = document.createElement("legend");
  legend.textContent = proposal.title;
  group.append(legend);
  const error = document.createElement("p");
  error.id = "review-error-" + ++formNumber;
  error.setAttribute("role", "alert");
  const controls = proposal.fields.map((field, index) => {
    const label = document.createElement("label");
    const control = makeControl(field);
    control.required = true;
    control.id = error.id + "-" + index;
    label.htmlFor = control.id;
    label.textContent = field.label;
    group.append(label, control);
    return { field, control };
  });
  const button = document.createElement("button");
  button.type = "submit";
  button.textContent = proposal.submit;
  group.append(error, button);
  form.append(group);
  let sent = false;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (sent) return;
    error.textContent = "";
    const data: Record<string, string> = {};
    for (const { control } of controls) {
      control.removeAttribute("aria-invalid");
      control.removeAttribute("aria-describedby");
    }
    for (const { field, control } of controls) {
      const value = control.value;
      const valid =
        field.type === "select"
          ? field.options.includes(value)
          : value.length <= field.maxLength &&
            value.trim() !== "" &&
            !/[<>]/.test(value);
      if (!valid) {
        error.textContent =
          field.type === "select"
            ? `Choose an option for ${field.label}.`
            : `Enter plain text for ${field.label} (up to ${field.maxLength} characters, without angle brackets).`;
        control.setAttribute("aria-invalid", "true");
        control.setAttribute("aria-describedby", error.id);
        control.focus();
        return;
      }
      data[field.id] = value.trim();
    }
    sent = true;
    group.disabled = true;
    submit(Object.freeze(data));
  });
  return form;
}
