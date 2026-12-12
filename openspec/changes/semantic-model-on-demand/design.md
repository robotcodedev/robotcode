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
| model built, dropped after the analysis | 20.3–20.4 s | 15.6–15.7 s | 829 MB | 12.2 MB |

The extra cost of today's model path is mostly garbage collection over the objects the kept models hold (in that part: 660,000 more GC-tracked objects, +1.4 s GC on the first analysis and +1.3 s on the restore) and pickling them. Building the model for one file again, with its imports loaded, costs (legacy / model, ms): 0.9 / 1.3 for 25 lines, 2.6 / 4.2 for the median of 56 lines, 5.2 / 7.6 for 153 lines (90 % of the files are smaller), 13 / 19 for 475 lines, 150 / 230–260 for the three largest resource files (3,700–5,560 lines), 200–256 / 248–294 for the largest suites (2,700–2,800 lines). That is about what one edit of that file costs today, since every edit analyzes the file again.

## Goals / Non-Goals

**Goals:**
- Only documents whose features read the model keep it: those open in the editor, and those a feature asks it for.
- Workspace analysis, `analyze code` and the restore from the cache cost about what they cost on the legacy path.
- Features, diagnostics, references and definitions answer as before.

**Non-Goals:**
- No change to the `SemanticAnalyzer`: it still builds the model in every analysis. Skipping the token detail for documents that are not open saves the rest (0.5–0.8 s on the first analysis of those 718 files) but needs the analyzer split; that is a later change.
- No `range` property on `SemanticToken` (measured: −10–15 % for one rebuild of the largest files, nothing measurable below); with models kept only for open documents its gain is small.
- No change to `collect_documents` of `analyze code` (opens every workspace file before it filters by the given paths); it concerns both paths and is a fix of its own.
- No CLI query features; they need references and definitions, which stay for every file.

## Decisions

### D1: The builder decides at the build whether the namespace keeps the model

`NamespaceBuilder` gets a `keep_semantic_model` flag, `True` by default, so that callers outside the document cache (analyzer tests, `dump_model`) keep theirs. With `False`, the namespace is created without the model the analysis built. `DocumentsCacheHelper` passes `True` when the document is open in the editor (`TextDocument.opened_in_editor`) or the build is one asked for by `get_semantic_model` (D2), and `False` otherwise.

*Alternative considered:* drop the model from the finished namespace in `DocumentsCacheHelper`. Rejected: the namespace would exist with the model for a moment and need a setter; the builder creates it once.

### D2: `DocumentsCacheHelper.get_semantic_model(document)` builds the model on request

The accessor returns `None` when the model path is off. Otherwise it returns the model of the document's namespace; when that namespace has none (the document is not open, its namespace was restored from the cache, or it was analyzed before `didOpen`), it builds the namespace again with `keep_semantic_model=True` and returns its model.

- **Without `namespace_invalidated`:** the rebuilt namespace replaces the cached one the way `_invalidate_namespace` removes it, but without that event. Its diagnostics, references and definitions are those of the replaced namespace; the event would make the semantic tokens and the diagnostics refresh for nothing, and the semantic tokens' refresh would bring the client back with another request.
- **Once per document:** the check and the rebuild run under a lock of the document, so that two requests that arrive together build it once.
- **Only for this build:** the request is a flag on the document for the time of the rebuild, not a lasting mark. A later analysis of a document that is not open drops the model again.
- **Readers:** the ten language-server places and `dump_model.py` ask the accessor instead of reading `namespace.semantic_model`. `Namespace.semantic_model` stays and is `None` for a namespace without a model.

*Alternative considered:* build the model at `didOpen`. Rejected as the only trigger: features also run for documents that are not open (tests, `dump-model`, later CLI queries), and in the editor the first request after opening, the semantic tokens, comes at once anyway.

### D3: Closing a document drops its model

`DocumentsCacheHelper` listens to `did_close` of its documents manager and drops the model from the namespace of the closed document; the namespace with its diagnostics and references stays. Without this, every document opened during a session would keep its model until its next analysis.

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
- **`semantic-model-call-hierarchy`**, **`semantic-model-workspace-refactorings`:** outgoing calls and the cross-file query layer get the models of files that are not open from the accessor, one file at a time; incoming calls keep using `keyword_references`.

## Risks / Trade-offs

- **[The first feature request after opening a file waits for one analysis]** → under 10 ms for nine of ten files, 0.2–0.3 s for the largest, measured; about one edit.
- **[A reader still uses `namespace.semantic_model` and silently gets `None`, so the feature falls back to the legacy path until the cleanup]** → all readers move to the accessor in one task, verified with a search, and the model comparison suites run with documents that are not open.
- **[Rebuilds repeat when something keeps dropping the model]** → only an analysis while the document is not open, or closing it, drops the model; the availability tests count the analyses.
- **[A rebuild without `namespace_invalidated` leaves another holder with the old namespace]** → the old and the new namespace have the same diagnostics, references and definitions; the project index is updated by the build as after every analysis.

## Migration Plan

Nothing to migrate. After the implementation, the `.robotcode_cache` directories in the repository are deleted once, after `lsof +D` shows that no process has them open.
