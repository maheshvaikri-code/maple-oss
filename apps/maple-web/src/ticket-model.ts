/** Pins the synthetic training set, feature extraction and abstention rule. */
export const MODEL_ID = "maple-ticket-en-v1";

const examples = {
  billing: [
    "card charged twice",
    "duplicate charge",
    "refund request",
    "wrong invoice",
    "payment failed",
    "billing error",
    "subscription renewal",
    "receipt missing tax",
    "unexpected fee",
    "cancel subscription",
    "credit card payment",
    "bill too high",
  ],
  access: [
    "reset password",
    "login failed",
    "account locked",
    "sign in problem",
    "authentication code expired",
    "forgot password",
    "unlock account",
    "access denied",
    "cannot log in",
    "verification code",
    "two factor authentication",
    "recover username",
  ],
  delivery: [
    "track package",
    "delayed shipment",
    "delivery late",
    "tracking number missing",
    "parcel lost",
    "shipping address",
    "order never arrived",
    "package damaged",
    "courier delay",
    "delivery date",
    "order shipped",
    "marked delivered",
  ],
};

// Generic support language should not determine a route on its own.
const stopWords = new Set(
  "wrong failed error missing unexpected too high problem cannot two number never marked request".split(
    " ",
  ),
);

function tokens(text: string) {
  return new Set(text.toLowerCase().match(/[a-z]{3,}/g));
}

function normalize(row: number[]) {
  const length = Math.hypot(...row);
  return length ? row.map((value) => value / length) : row;
}

// Fit once at import. Each document contributes one vote per distinct word.
// L2 normalizing the sum gives the same direction as normalizing the mean.
const labels = Object.keys(examples);
const documents = Object.values(examples).map((group) => group.map(tokens));
const vocabulary = [...tokens(Object.values(examples).flat().join(" "))].filter(
  (word) => !stopWords.has(word),
);
const centroids = documents.map((group) =>
  normalize(vocabulary.map((word) => group.filter((doc) => doc.has(word)).length)),
);

/** Return independent kernel inputs for cosine scoring in billing, access, delivery order. */
export function ticketFeatures(text: string): { weights: number[][]; features: number[] } {
  if (
    typeof text !== "string" ||
    text.length > 1000 ||
    [...text].length > 500 ||
    !text.trim() ||
    /[\p{C}\p{Zl}\p{Zp}]/u.test(text)
  ) {
    throw new TypeError("Enter 1 to 500 printable characters with some non-space text.");
  }
  const words = tokens(text);
  return {
    weights: centroids.map((row) => row.slice()),
    features: normalize(vocabulary.map((word) => Number(words.has(word)))),
  };
}

/** Abstain on weak or competing evidence. Similarities are not probabilities. */
export function ticketLabel(scores: number[]): string {
  if (
    !Array.isArray(scores) ||
    scores.length !== labels.length ||
    Array.from(scores).some((score) => !Number.isFinite(score) || score < 0 || score > 1.000001)
  ) {
    throw new TypeError("Expected three nonnegative cosine scores.");
  }
  const [best, second] = [...scores].sort((a, b) => b - a);
  return best < 0.1 || second >= best * 0.4 ? "uncertain" : labels[scores.indexOf(best)];
}
