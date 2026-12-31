# Studio ecosystem retrospective

The same component can support standalone use, an existing Studio destination and a limited lab exercise. Displaying those separately prevents a registry hit from implying a live service or permission to change it.

Browser review found that blocking conflicts alone was insufficient. The user also needed a way to recover an edited draft. The [recovery regression](../qa/unification.md#recovery-recheck-at-dbcfae10) now covers both a refused command and a lost reply after the server commits. Future exercise panels should reuse the same refresh boundary and keep private content out of cross-role activity.
