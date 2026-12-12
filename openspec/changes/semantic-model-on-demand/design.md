# Design: semantic-model-on-demand

## Context

See proposal.md for the motivation. Today, with the semantic-model path enabled:
- the `SemanticAnalyzer` builds the `SemanticModel` in the same pass as the diagnostics and references, and `NamespaceBuilder` hands it to every `Namespace`;
- `DocumentsCacheHelper` keeps the namespace in the document's cache, and for a document without a version (not open in the editor) it also stores `namespace.to_data()` in the namespace disk cache (`_namespace_is_cacheable`), model included. The namespace of a document open in the editor is never stored;
- `Namespace.from_data()` restores the pickled model: it gives it the rebuilt variable scope, builds its indexes and maps the keyword and import ids back with `serialization.resolve_references()`. The statements' `__getstate__` turns their references into those ids. Nothing else pickles the model.

Readers of `namespace.semantic_model`: ten places in the language server (code action documentation, quick fixes, refactorings, debugging utils, inlay hints, inline values, selection ranges, semantic tokens, signature help), all for requests about one document, and `dump_model.py`. References, rename, code lens, hover, goto, symbols and the diagnostics do not read the model; the namespace itself only stores and serializes it.

Measured on a 718-file part of a 44,000-file project (Robot Framework 7.5, Python 3.15, CPU time, two rounds each, same 461 diagnostics in every run):

| | first analysis | restore from the cache | peak memory | namespace cache |
|---|---|---|---|---|
| legacy path | 19.5–20.0 s | 15.5–15.8 s | 815 MB | 12.1 MB |
| model path today | 22.2–22.9 s | 17.2–17.3 s | 933 MB | 47.8 MB |
| model built with `SemanticToken.range` computed on access, dropped after the analysis | 20.3–20.4 s | 15.6–15.7 s | 829 MB | 12.2 MB |

The extra cost of today's model path is mostly garbage collection over the objects the kept models hold (in that part: 660,000 more GC-tracked objects, +1.4 s GC on the first analysis and +1.3 s on the restore) and pickling them. Building the model for one file again, with its imports loaded, costs (legacy / model, ms): 0.9 / 1.3 for 25 lines, 2.6 / 4.2 for the median of 56 lines, 5.2 / 7.6 for 153 lines (90 % of the files are smaller), 13 / 19 for 475 lines, 150 / 230–260 for the three largest resource files (3,700–5,560 lines), 200–256 / 248–294 for the largest suites (2,700–2,800 lines). That is about what one edit of that file costs today, since every edit analyzes the file again.

## Goals / Non-Goals

**Goals:**
- Only documents whose features read the model keep it: those open in the editor, and those a feature asks it for.
- Workspace analysis, `analyze code` and the restore from the cache cost about what they cost on the legacy path.
- Features, diagnostics, references and definitions answer as before.

**Non-Goals:**
- No change to the `SemanticAnalyzer`: it still builds the model in every analysis. Skipping the token detail for documents that are not open saves the rest (0.5–0.8 s on the first analysis of those 718 files) but needs the analyzer split; that is a later change.
- No change to `collect_documents` of `analyze code` (opens every workspace file before it filters by the given paths); it concerns both paths and is a fix of its own.
- No CLI query features; they need references and definitions, which stay for every file.

## Decisions

### D1: The builder decides at the build whether the namespace keeps the model

`NamespaceBuilder` gets a `keep_semantic_model` flag, `True` by default, so that callers outside the document cache (analyzer tests, `dump_model`) keep theirs. With `False`, the namespace is created without the model the analysis built. `DocumentsCacheHelper` passes `True` for the namespace of a document open in the editor (`TextDocument.opened_in_editor`) and for the namespace it builds for a model on request (D2), and `False` otherwise.

*Alternative considered:* drop the model from the finished namespace in `DocumentsCacheHelper`. Rejected: the namespace would exist with the model for a moment and need a setter; the builder creates it once.

### D2: The document cache gives a namespace with its model, building it on request

`DocumentsCacheHelper.get_namespace_with_semantic_model(document)` returns the document's namespace when it has a model, and that is the namespace of every document analyzed while open. Otherwise, with the model path on, it returns a second namespace of the document that it builds with the model and keeps as a cache entry of its own. `get_semantic_model(document)` is the model of that namespace, `None` with the model path off.

- **The document's namespace stays untouched:** the accessor gets it with `get_namespace()`, which waits for a build that is already running instead of starting another, and never removes or replaces it. The second namespace is built from the same text and imports, but outside the namespace cache, the project index and the events, so the diagnostics, references and definitions of the document come from its namespace alone. A review of the first version, which replaced the document's namespace, found that a request arriving while the diagnostics loop rebuilds an open document after an edit started a second, parallel analysis, and left a namespace without a model in `INITIALIZED_NAMESPACE` and the project index; measured: two analyses for one edit.
- **How long it stays:** the second namespace is a cache entry of the document, so a change of the text removes it with all others, and every invalidation of the document's namespace (its imports changed) removes it too. Until then a second request uses it.
- **Namespace and model of one analysis:** the readers take the namespace from the accessor and read `namespace.semantic_model` from it, so the model and the finder, imports and variables they use belong to the same analysis even while the user types. The ten language-server places and `dump_model.py` do so; `Namespace.semantic_model` is `None` for a namespace without a model.

*Alternatives considered:*
- Build the model at `didOpen`: features also run for documents that are not open (tests, `dump-model`, later CLI queries), and in the editor the first request after opening, the semantic tokens, comes at once anyway.
- Drop the model again after each request for a document that is not open: every request would cost an analysis; the model comparison suites ask documents that are not open thousands of times, and so would later workspace features.

### D3: Closing a document drops its model

`DocumentsCacheHelper` listens to `did_close` of its documents manager, drops the model from the namespace of the closed document and removes a namespace built for its model (D2); the namespace with its diagnostics and references stays. Without this, every document opened during a session would keep its model until its next analysis. A document that `didOpen` created loses its whole namespace on closing anyway, because `revert` restores its first version; the drop matters for the documents the workspace knew before they were opened, the usual case in the editor.

### D4: The namespace cache stores no model

`NamespaceData` loses `semantic_model`; `to_data()` and `from_data()` lose their model part. With it go the code that only served the cache: the `__getstate__`/`__setstate__` of the statements and of `SemanticModel` (the latter from `semantic-model-cache-size`), `_slot_values`/`_set_slot_values`, and `serialization.py` with `resolve_references()`. The cache meta keeps `semantic_model_enabled`, because the stored diagnostics and references still come from the analyzer of that path. Old entries need no handling; each RobotCode version has its own cache, and the repository caches are deleted once.

### D5: Tests

- A new module `test_semantic_model_availability.py` with one test per scenario of `semantic-model-availability`, counting the analyses of the suite with a spy on `SemanticAnalyzer.run`. The part of "Analysis of a project" that no file keeps its model asserts an absence and gets no test of its own; its diagnostics are covered by the analyze tests.
- `test_namespace_cache_restore.py`: the documentation targets and the debug expression after a restart stay and now go through the rebuild; the checks that a restored model holds the objects of the restored namespace go with the requirement. The cache-size test stays.
- The language-server tests that read `namespace.semantic_model` of a document that is not open ask the accessor. The pickle tests of the model go (`test_serialization.py`, `test_parent_pointers_survive_pickle`, the model tests of `test_namespace_data.py`). Analyzer tests that build their namespace without the document cache are unchanged (D1 default).

### D6: Measurement

The subtree runs of the context table are repeated with the change: the first analysis and the restore within about 5 % of the legacy path, peak memory and namespace cache within 5 % of it, same diagnostics; and the one-file rebuild costs of the context, model column, unchanged.

### D7: What other plans need to know

- **`semantic-model-switchover`:** the Level-E budget for the model size per file (pickle-size estimate) and the pickle round trip with `resolve_references()` no longer apply (task 1.3); the overhead budget stays.
- **`semantic-model-cleanup`:** its design assumes that the scope API can use the model "once every namespace has one", and task 5.4 removes `local_scopes` from `NamespaceData`. A namespace restored from the cache or analyzed while its document is not open has no model, so the scope API asks the accessor or keeps `local_scopes` and `ScopeTree` for those namespaces.
- **`semantic-model-feature-tests`:** the fixture's check that a suite has a `SemanticModel` (task 2.1, design D1) asks the accessor.
- **`semantic-model-call-hierarchy`**, **`semantic-model-workspace-refactorings`:** outgoing calls and the cross-file query layer get the models of files that are not open from the accessor, one file at a time; incoming calls keep using `keyword_references`. The accessor keeps each model it builds until the file changes; a feature that walks many closed files builds their models without keeping them, so that it does not keep a model per file.

### D8: `SemanticToken.range` is computed when it is read

`range` stops being a dataclass field that `__post_init__` fills; a property builds the `Range` from `line`, `col_offset` and `length` on each read. The analysis builds the model of every file even when it drops it afterwards, so the three objects per token are created and collected for every file: measured on the subtree of the context, the first analysis takes 23.2–23.5 s with the field and 21.5–21.7 s with the property (legacy 20.4 s), with 6.4–6.6 s against 5.0–5.1 s of garbage collection. A read now creates a new `Range`; nothing assigns `range` or changes it in place, and the features that read it answered within 4 % of their earlier times on a 4,658-line file. `_mark_argument_uses_in_token`, the only reader in the analyzer, compares `line` and `col_offset` directly. `json_dump.py` no longer lists `range` as a skipped field, since it is no field any more; the dump does not change.

*Alternative considered:* keep the field and leave it out of nothing but the pickled state. Rejected: the cost is in creating and collecting the objects during the analysis, not in pickling them.

## Risks / Trade-offs

- **[The first feature request after opening a file waits for one analysis]** → under 10 ms for nine of ten files, 0.2–0.3 s for the largest, measured; about one edit.
- **[A reader takes the namespace from `get_namespace()` and silently gets one without a model, so the feature falls back to the legacy path until the cleanup]** → all readers move to the accessor in one task, verified with a search, and the model comparison suites run with documents that are not open.
- **[A document holds two namespaces while its own has no model]** → only documents analyzed while not open; an edit, an invalidation or closing it in the editor removes the second one.
- **[Requests for many documents that are not open keep a model each]** → in the editor only documents that are open get requests; a later feature that walks many closed files builds their models without keeping them (D7).
- **[Analyses repeat when something keeps dropping the model]** → the availability tests count the analyses, also for a request during the analysis after an edit.

## Migration Plan

Nothing to migrate. After the implementation, the `.robotcode_cache` directories in the repository are deleted once, after `lsof +D` shows that no process has them open.
