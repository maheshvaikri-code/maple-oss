/** Render an untrusted JSON proposal as inert text. No HTML, styles, links or actions. */
export function reviewCard(value: unknown): HTMLElement {
  const valid = (v: unknown, n: number): v is string =>
    typeof v === "string" && !!v.trim() && v.length <= n;
  if (!value || typeof value !== "object" || Array.isArray(value))
    throw new TypeError("Invalid card");
  const { title, body, items } = value as Record<string, unknown>;
  if (
    !valid(title, 128) ||
    !valid(body, 16384) ||
    Object.keys(value).some((k) => !["title", "body", "items"].includes(k))
  )
    throw new TypeError("Invalid card");
  const article = document.createElement("article");
  const heading = document.createElement("h3");
  heading.textContent = title;
  const p = document.createElement("p");
  p.textContent = body;
  article.append(heading, p);
  if (items !== undefined) {
    if (!Array.isArray(items) || items.length > 8)
      throw new TypeError("Invalid items");
    const list = document.createElement("ul");
    for (const item of items) {
      if (!valid(item, 256)) throw new TypeError("Invalid item");
      const li = document.createElement("li");
      li.textContent = item;
      list.append(li);
    }
    article.append(list);
  }
  return article;
}
