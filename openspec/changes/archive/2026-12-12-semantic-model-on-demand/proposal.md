# Proposal: semantic-model-on-demand

## Why

With the semantic-model analysis path enabled, every file of the workspace keeps its `SemanticModel` in memory and in the namespace disk cache, although only editor features for open documents and `dump-model` read it. On a 718-file part of a 44,000-file project this costs the first analysis 2.2–2.9 s more than the legacy path, the restore from the cache 1.7 s more, 118 MB more memory and four times the cache. The analysis itself is not the cause: building the model with its token ranges computed only when read, and dropping it right after the analysis, brings all four back to about the legacy level, with the same diagnostics.

## What Changes

- A namespace keeps its semantic model only while its document is open in the editor. After the analysis of any other document the model is dropped.
- A feature that needs the model of a document without one gets it built on request: the document is analyzed again with the model, as after an edit, into a namespace of its own that stays until the document or its imports change; the document's namespace with its diagnostics and references stays as it is. With the imports already loaded, this takes under 10 ms for nine of ten files of that project and 0.2–0.3 s for its largest files.
- The namespace disk cache stores no semantic model. A namespace restored from the cache has none; it gets one when a feature asks for it.
- The code that only served storing the model in the cache goes: the pickled state of the model and its nodes, and `resolve_references()`.
- `SemanticToken.range` is computed when it is read instead of being built with every token. The analysis still builds the model of every file, and the `Range` and two `Position` objects per token cost the first analysis of that 718-file part about 1.8 s of garbage collection.
- Nothing changes on the legacy path, in the analysis, in the diagnostics and in what the features answer. The references and definitions stay available for every file, so the planned project-wide CLI queries (#698, #699, #700, #616) keep their data.

## Capabilities

### New Capabilities

- `semantic-model-availability`: which documents keep a semantic model, how a feature gets one for a document without it, and that the namespace cache stores none.

### Modified Capabilities

- `namespace-cache`: the requirements about a semantic model restored from the cache are replaced by one about the features of a file opened after its namespace was restored: they answer as for a fresh analysis.

## Impact

- **Code** (`packages/robot/src/robotcode/robot/diagnostics/`): `document_cache_helper.py` (when the model is kept, building it on request), `namespace.py` (`NamespaceData` without a model, `from_data` without the model part), `semantic_analyzer/model.py`, `nodes.py` and `serialization.py` (pickled state and reference resolution removed; `SemanticToken.range` as a property), `semantic_analyzer/json_dump.py` (its field contract). The model readers in `packages/language_server/src/robotcode/language_server/robotframework/parts/` (code actions, debugging utils, inlay hints, inline values, selection ranges, semantic tokens, signature help) and `packages/analyze/src/robotcode/analyze/dump_model.py` ask for the model instead of reading it from the namespace.
- **Tests**: the tests that read `namespace.semantic_model` of a document that is not open; the restore tests in `test_namespace_cache_restore.py`; the pickle tests of the model (`test_serialization.py`, the pickle test in `test_parent_navigation.py`, the model tests in `test_namespace_data.py`).
- **Cache**: the namespace entries lose the model; the `.robotcode_cache` directories in the repository are deleted once after the implementation.
- **Plans**: `semantic-model-switchover` (the Level-E budget for the pickled model size per file no longer applies), `semantic-model-cleanup` (the scope API cannot assume a model in every namespace, and `local_scopes` stays in `NamespaceData` as long as restored namespaces need it), `semantic-model-feature-tests` (the fixture's check that the model is on asks for the model), `semantic-model-call-hierarchy` and `semantic-model-workspace-refactorings` (models of files that are not open are built on request).
- Not breaking.
