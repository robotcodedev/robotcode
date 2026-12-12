# Tasks: semantic-model-on-demand

## 1. Plans of other changes

- [x] 1.1 Carry the notes of design D7 into `semantic-model-switchover`, `semantic-model-cleanup`, `semantic-model-feature-tests`, `semantic-model-call-hierarchy` and `semantic-model-workspace-refactorings`; verify with `openspec validate <change> --strict` for each

## 2. The model only where it is read

- [x] 2.1 Give `NamespaceBuilder` the `keep_semantic_model` flag of design D1, let `DocumentsCacheHelper` keep the model for documents open in the editor, add `get_semantic_model()` of design D2 and drop the model when a document is closed (D3). Add `test_semantic_model_availability.py` with one test per scenario of the spec `semantic-model-availability` (D5); verify that all pass on all Robot Framework versions and that "Feature after closing" and "File opened after a restart" fail without the change
- [x] 2.2 Let the ten readers in the language-server parts and `dump_model.py` ask `get_semantic_model()` instead of reading `namespace.semantic_model`, and do the same in the language-server tests that read the model of a document that is not open; verify that a search finds no read of `namespace.semantic_model` left outside `namespace.py` and the document cache, and that the `test_*_model.py` suites, `test_semantic_tokens_flag_parity.py`, `test_semantic_tokens_variables.py` and the dump-model tests pass

- [x] 2.3 Make `SemanticToken.range` the property of design D8: remove the field and `__post_init__`, remove the skipped `range` from `json_dump.py` and let `_mark_argument_uses_in_token` compare `line` and `col_offset`; verify that the semantic-analyzer tests, the JSON-dump tests, `test_semantic_model_availability.py` and the `test_*_model.py` suites pass

- [x] 2.4 Rework the accessor after the review (design D2): `get_namespace_with_semantic_model()` returns the document's namespace when it has a model and otherwise a namespace built with the model as a cache entry of its own, outside the namespace cache, the project index and the events; it never removes the document's namespace, and the flag and the lock go; closing removes that entry too (D3); the readers take the namespace from it and read its model. Add the tests of "Request during the analysis after an edit" and "Second request"; verify that the availability tests pass on all Robot Framework versions, that the first one fails with the accessor of 2.1, and that the `test_*_model.py` suites pass

## 3. The namespace cache without the model

- [x] 3.1 Remove the model from `NamespaceData`, `to_data()` and `from_data()`, and remove the pickled state of the statements and of `SemanticModel`, `_slot_values`/`_set_slot_values` and `serialization.py` (design D4) with their tests; adapt `test_namespace_cache_restore.py` to the `namespace-cache` delta (D5). Verify that the three scenarios of "Features of a file opened after a restart answer as for a fresh analysis" and the cache-size test pass on all Robot Framework versions
- [x] 3.2 Rewrite the section "Serialization (NamespaceData)" and the `serialization.py` entry of the module tree in `dev-docs/semantic-model.md` to describe that the model is kept only for open documents and built on request; verify that no paragraph of the document still describes a pickled model

## 4. Final check

- [x] 4.1 Measure as in design D6 (subtree of the project of the context, Robot Framework 7.5, Python 3.15, CPU time, two rounds, legacy and model path, first analysis and restore, peak memory, namespace cache, diagnostics; one-file rebuild costs) and note the numbers in this task; verify the criteria of D6
  - Measured 2026-12-12 with the change including design D8, quiet machine apart from an idle VM, four rounds each (CPU, peak memory, namespace cache), the same 922 diagnostic lines in every run:
    - legacy path: first analysis 19.9–22.1 s (median 20.2 s), restore 15.8–18.0 s (median 16.3 s), 815/804 MB, 12.03 MB;
    - model path: first analysis 20.7–22.2 s (median 21.7 s), restore 16.0–17.7 s (median 16.1 s), 826/805 MB, 12.21 MB;
    - before D8 the first analysis took 23.2–23.5 s (+15 %).
  - First analysis +4 % (best runs) to +7 % (medians), restore and memory equal, namespace cache +1.5 %; the rest of the first analysis is the token detail the analysis builds for every file (a later analyzer split).
  - One-file rebuild with the model, best of five (ms): 1.1 (25 lines), 3.7 (56), 7.4 (153), 18.6 (475), 230 (3,702), 242 (5,560), 203 (4,939), suites 8.2 (158), 50.8 (733), 237 (2,813), 290 (2,744) — at or below the context's numbers.
- [x] 4.2 Delete the `.robotcode_cache` directories in the repository once, after `lsof +D` shows that no process has them open; then `hatch run test:test` is green on all Robot Framework versions, `hatch run lint:all` is clean and `openspec validate semantic-model-on-demand --strict` passes
