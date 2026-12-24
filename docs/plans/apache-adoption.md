# Apache adoption verification

1. Preserve author credits and replace current licensing claims in project
   metadata, documentation and integrations. Keep historical decisions intact.
2. Compare Python syntax trees excluding the removed notices and package
   license constant. Verify that package attribution checks pass.
3. Build the Python wheel, sdist and local npm archive. Inspect actual contents
   against the official license digest and check package identifiers.
4. Run regression checks and independent review. Record release boundaries.
