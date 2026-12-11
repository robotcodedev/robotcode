# Tasks: semantic-model-cache-size

## 1. Cache entry without the scope and the indexes

- [x] 1.1 Add the tests of design D3 to `tests/robotcode/language_server/robotframework/parts/test_namespace_cache_restore.py`, one per scenario of the `namespace-cache` delta. Verify on the current code that the size test fails (the entry with 1,000 variables is several hundred KB larger) and that the restore test passes
- [x] 1.2 Give `SemanticModel` the `__getstate__` of design D1 in `semantic_analyzer/model.py`. Verify that both tests of 1.1 pass on all Robot Framework versions (`hatch run test:test -k test_namespace_cache_restore`), and that `test_serialization.py`, `test_parent_navigation.py`, `test_namespace_data.py` and `test_namespace_cache.py` stay green

## 2. Final check

- [x] 2.1 Measure again with `playground/issue-632/gen632.py` (literal variant, Robot Framework 7.5, CPU time, first analysis and restore, legacy and model path) and note the times and the namespace cache size in this task; verify that the model path is within about 15 % of the legacy path and that the namespace entries average below 500 KB per file
  - Measured 2026-12-11 on a quiet machine, CPU time (user + sys) of `robotcode analyze code`, three interleaved rounds:
    - legacy path: first analysis 5.6–5.8 s, restore 1.7–1.8 s, namespace entries 1.84 MB;
    - model path before the change: 9.1–9.2 s and 5.4–5.5 s, 106 MB;
    - model path after the change: 6.1 s and 2.0–2.1 s, 6.45 MB (53 KB per file).
  - The model path stays 7 % above the legacy path on the first analysis and 15 % (0.26 s) on the restore. A profile shows no dead data left: loading the model trees costs 0.1 s more, `resolve_references` and `build_index` 0.03 s; the rest is in the import resolution, which does the same work on both paths, most likely the garbage collector with the 121 models in memory.
- [x] 2.2 Delete the `.robotcode_cache` directories in the repository once, after `lsof +D` shows that no process has them open; then `hatch run test:test` is green on all Robot Framework versions, `hatch run lint:all` is clean and `openspec validate semantic-model-cache-size --strict` passes
