# Tasks: semantic-model-cache-size

## 1. Cache entry without the scope and the indexes

- [ ] 1.1 Add the tests of design D3 to `tests/robotcode/language_server/robotframework/parts/test_namespace_cache_restore.py`, one per scenario of the `namespace-cache` delta. Verify on the current code that the size test fails (the entry with 1,000 variables is several hundred KB larger) and that the restore test passes
- [ ] 1.2 Give `SemanticModel` the `__getstate__` of design D1 in `semantic_analyzer/model.py`. Verify that both tests of 1.1 pass on all Robot Framework versions (`hatch run test:test -k test_namespace_cache_restore`), and that `test_serialization.py`, `test_parent_navigation.py`, `test_namespace_data.py` and `test_namespace_cache.py` stay green

## 2. Final check

- [ ] 2.1 Measure again with `playground/issue-632/gen632.py` (literal variant, Robot Framework 7.5, CPU time, first analysis and restore, legacy and model path) and note the times and the namespace cache size in this task; verify that the model path is within about 15 % of the legacy path and that the namespace entries average below 500 KB per file
- [ ] 2.2 Delete the `.robotcode_cache` directories in the repository once, after `lsof +D` shows that no process has them open; then `hatch run test:test` is green on all Robot Framework versions, `hatch run lint:all` is clean and `openspec validate semantic-model-cache-size --strict` passes
