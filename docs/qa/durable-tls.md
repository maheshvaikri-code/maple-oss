# PostgreSQL TLS and login drill

G3 SRE evidence, 2026-12-23. Source checkout at 4a71c85 with local
durable changes, Darwin arm64, Python 3.12.16, PostgreSQL 17.12,
pg8000 1.31.8 and cryptography 51.0.1. Two consecutive runs passed.

## Reproduce

Use an unprivileged account, the durable extra and PostgreSQL 17
initdb, pg_ctl and postgres on PATH. Leave SSLKEYLOGFILE unset.
From the repository root run the following command.

```sh
python -m tools.durable_tls_drill
```

The drill uses a private temporary cluster and an ephemeral port on
127.0.0.1. The owner connects through a private Unix socket. The only
TCP login rule requires TLS and SCRAM-SHA-256 for two disposable accounts.
The server certificate expires in 15 minutes and names only the loopback
IP. Each invocation generates two independent certificate authorities.
No host trust store changes are needed. The process stops the server and
discards the cluster and test keys on normal exit.

## Observed output

```text
verified sender TLSv1.3
verified runner TLSv1.3
submitter and worker grants separated
wrong CA refused: DATABASE_UNAVAILABLE
wrong hostname refused: DATABASE_UNAVAILABLE
swapped password refused: DATABASE_UNAVAILABLE
SCRAM rejection confirmed, no logged passwords, server stopped
```

The script checked session_user and pg_stat_ssl, then queried both accounts'
submitter and scoped worker permissions. It checked the underlying certificate
verification exception for an issuer failure and for a hostname mismatch
when connecting as localhost. It also verified the server logged a failed
password authentication when the sender used the runner's password.
Neither generated password appeared in the server log.

Black, isort, Flake8 with an 88-character limit and mypy with
`--follow-imports=silent` passed after two E501 fixes. This exercise uses
real TCP and TLS on one machine. Separate-host routing, network partitions,
certificate rotation, client certificates and production credentials remain
outside this drill.
