# 189 • Local MAPLE Bot
Accepted for local development. Operator selects up to 16 trusted paths. The CLI validates the complete batch, builds one in-memory MAPLE lexical index, selects a matching chunk and prints a cited passage or reports no match. Errors terminate the command without partial answers. One process per operator. Restart to refresh.

A separate distribution keeps Core unchanged. Bundling a CLI into Core would simplify installs but add product surface. A hosted service would simplify embedding but require authentication and tenancy. Revisit before any network access or persistence.

G1 security boundary (CISO) — approve local use with trusted parent directories and stable files, regular UTF-8 inputs only, final symlink refusal, bounded reads, terminal control rejection, no execution or remote calls. No exception. Reopen for shared writable directories.
G1 data boundary (Head of Data) — caller owns sources and output. In-memory copy expires on process exit, with filename and line provenance. No transcript written by Bot. Shell history and redirected output remain operator controlled. Reopen for retention. No AI model used.
