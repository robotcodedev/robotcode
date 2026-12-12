# Tasks: semantic-model-on-demand

## 1. Plans of other changes

- [ ] 1.1 Carry the notes of design D7 into `semantic-model-switchover`, `semantic-model-cleanup`, `semantic-model-feature-tests`, `semantic-model-call-hierarchy` and `semantic-model-workspace-refactorings`; verify with `openspec validate <change> --strict` for each

## 2. The model only where it is read

- [ ] 2.1 Give `NamespaceBuilder` the `keep_semantic_model` flag of design D1, let `DocumentsCacheHelper` keep the model for documents open in the editor, add `get_semantic_model()` of design D2 and drop the model when a document is closed (D3). Add `test_semantic_model_availability.py` with one test per scenario of the spec `semantic-model-availability` (D5); verify that all pass on all Robot Framework versions and that "Feature after closing" and "File opened after a restart" fail without the change
- [ ] 2.2 Let the ten readers in the language-server parts and `dump_model.py` ask `get_semantic_model()` instead of reading `namespace.semantic_model`, and do the same in the language-server tests that read the model of a document that is not open; verify that a search finds no read of `namespace.semantic_model` left outside `namespace.py` and the document cache, and that the `test_*_model.py` suites, `test_semantic_tokens_flag_parity.py`, `test_semantic_tokens_variables.py` and the dump-model tests pass

## 3. The namespace cache without the model

- [ ] 3.1 Remove the model from `NamespaceData`, `to_data()` and `from_data()`, and remove the pickled state of the statements and of `SemanticModel`, `_slot_values`/`_set_slot_values` and `serialization.py` (design D4) with their tests; adapt `test_namespace_cache_restore.py` to the `namespace-cache` delta (D5). Verify that the three scenarios of "Features of a file opened after a restart answer as for a fresh analysis" and the cache-size test pass on all Robot Framework versions
- [ ] 3.2 Rewrite the section "Serialization (NamespaceData)" and the `serialization.py` entry of the module tree in `dev-docs/semantic-model.md` to describe that the model is kept only for open documents and built on request; verify that no paragraph of the document still describes a pickled model

## 4. Final check

- [ ] 4.1 Measure as in design D6 (subtree of the project of the context, Robot Framework 7.5, Python 3.15, CPU time, two rounds, legacy and model path, first analysis and restore, peak memory, namespace cache, diagnostics; one-file rebuild costs) and note the numbers in this task; verify the criteria of D6
- [ ] 4.2 Delete the `.robotcode_cache` directories in the repository once, after `lsof +D` shows that no process has them open; then `hatch run test:test` is green on all Robot Framework versions, `hatch run lint:all` is clean and `openspec validate semantic-model-on-demand --strict` passes
