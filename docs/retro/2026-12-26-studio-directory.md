# Retrospective • Studio directory • 2026-12-26

## Facts

Class L, local synthetic qualification. First contract commit at 20:30 CST through the qualification record at 21:08. Two findings reached independent review and were resolved in ff8307e. The [test record](../qa/studio-directory.md) includes the clean regression run and skips. The guide requested in independent QA landed in fa08f2d. No external deployment.

## Keep

Freeze the storage, adapter and browser contracts before parallel work. Use a private terminal and separate processes to test the actual enrollment and provisioning path. Check the old session after reactivation as well as during suspension. Keep PostgreSQL authorization independent of the administrator.

## Root causes and changes

- Empty filter returned every scoped record → no predicate reached the list function → parsing removed blank values → validation ran after normalization → tests emphasized invalid expressions over empty input → the adapter lacked coverage of distinctions between omitted and explicitly empty parameters. Preserve blanks and test empty, unknown and repeated keys in tests/test_studio_scim.py.
- Bearer could reach a file → launcher wrote to standard output → redirection was allowed → interactive use was assumed → the check covered token handling after issuance → the initial process boundary lacked a negative test. Reject redirected output before issuance and cover it in tests/test_directory_boundary.py.

Both changes are included in this phase. For future protocol reviews, add explicit absent, empty and duplicate cases to the review checklist and test terminal output separately from input. No doctrine change made.

## Limits observed

The first terminal probe waited for process completion while the pseudo-terminal remained open. Read the enrollment confirmation and separately check process exit. Browser keyboard entry and CSS zoom alone do not establish accessibility across dialogs. A thousand synthetic accounts on one host do not establish production capacity. Soft retirement preserves identity data. Keep real users out until the [privacy conditions](../qa/studio-directory-privacy.md) are resolved.
