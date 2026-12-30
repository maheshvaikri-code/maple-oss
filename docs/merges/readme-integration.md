# README integration council

The owner authorized a source PR and merge after CI. Reviewed 6c9774e4..6a13d3f9. Only council and verification records follow.

| Reviewer | Verdict |
| --- | --- |
| Code Reviewer | [Pass](../reviews/readme-integration.md) |
| Security Reviewer | [Approved](../qa/readme-integration-security.md) |
| QA Engineer | [Pass](../qa/readme-integration-independent.md) |
| Project Reviewer | [Approved](../reviews/readme-integration-scope.md) |

Unanimous conditional approval. The targeted [platform checks](../qa/readme-platform.md) ran again with disposable PostgreSQL and loopback NATS before submission. Selected output follows.

~~~text
503 passed in 6.55s
10 guides 643 links 41 diagrams errors []
default 41 processed
dark 41 processed
README has all 5 required sections
~~~

Require green hosted checks on the PR, identical base and head revisions at merge and a tree comparison after squash. No product release, deployment or infrastructure changes. Revert the squash as one unit to restore the previous guides.
