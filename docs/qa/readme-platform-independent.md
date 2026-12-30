# Independent README verification

**G5 QA pass for preservation and first-run usability** · README blob `10f16f8c2d5c0f1a777f478217299c0e7092cd66` against `b4c3e1e2`.

Compared headings, badges and fenced blocks with Python, checked local file existence and same-page links, and ran each Python example in a fresh interpreter from the checkout. All five Python and eight shell blocks were preserved verbatim. The revised architecture diagram retains live and durable delivery, human review, Studio and Observe. The other fourteen diagrams were unchanged.

```text
topics 18
old headings 47 missing set()
duplicate headings []
lost badges set()
bad fragments []
missing local targets []
Mermaid diagrams 15
```

The top Quick Start link leads directly to the in-memory example. Installation appears immediately above it. Selected output from the five successful runs follows.

```text
worker Hello, MAPLE!
{'passed': True, 'reason': 'passed', 'attempted_tools': ['classify'], 'spent': 1, 'outcome_passed': True, 'trajectory_passed': True}
https://example.test/handbook/17
interrupted []
completed ['Select Reset password.']
{'mailbox': {'profile': 'maple.mailbox/0.1', 'from': {'name': 'research', 'domain': 'aroora.ai'}, 'to': {'name': 'harabot', 'domain': 'autonetes.ai'}}}
```

`git diff --check b4c3e1e2 -- README.md` exited 0. This check excludes network access, shell execution of README examples, diagram rendering and the full repository suite.
