# ADR 221 · Shared HTTP request validation

Use a private standard-library module with a single strict JSON object parser and framing validator. Maintain service-specific byte budgets, authorization order and error renderers. Designer keeps its 400 size response and Web its strict media type and 415. Enterprise adds an exact allowlist at the command envelope. User state, tool arguments and event data are owned by downstream validators. Do not silently remove fields.

CISO design review for local synthetic use. Treat client lengths, JSON names and input values as untrusted. Denials must precede mutation. Never log raw request data. Distinguish admission attempts from successful execution. No risk waiver. A uniform replacement error envelope would break clients. Retain established error codes and test each mapping.

Graphify unavailable. Local AST inspection traced RunServer body readers, enterprise preflight, Studio requests and the shared gateway dispatch. Changes exclude outbound response parsers, signed token parsing, application-defined data and protocol codecs.
