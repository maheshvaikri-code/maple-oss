# Stage policy verification

Private synthetic macOS checks, Python 3.12. The original selected agent, contract, workflow and graph baseline on 7783d26 was followed by a focused evaluator run. Independent review found equal policy identities for boolean and integer operands. A failing regression reproduced that mismatch. The parser now stores the operand type for structural comparison. After correction, the invoice example and the local autonomy, Harness, Observe, Connect, graph, conditional and release workflow selection passed.

```text
105 passed, 3 deselected in 0.21s
1 failed, 39 deselected in 0.03s
40 passed in 0.02s
Success: no issues found in 2 source files
Invoice example passed
2193 passed, 11 deselected in 58.87s
```

The final selection used pytest -o addopts= with the marker expression not durable. The 11 deselected cases need dedicated durable infrastructure. No persistence changed. The 40 focused tests are included in the larger run. Pytest emitted the existing asyncio fixture scope warning.

The independent QA engineer checked the document size, rule count and identifier bounds at their limits and one unit on each side. Scope mismatch, required facts, deny precedence, target matching, strict comparisons, malformed JSON, duplicate keys, clock rollback and cooperative deadlines are covered. The tests do not demonstrate runtime enforcement.
