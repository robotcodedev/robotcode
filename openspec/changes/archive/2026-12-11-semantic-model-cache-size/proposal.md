# Proposal: semantic-model-cache-size

## Why

With the semantic-model analysis path enabled, every entry of the namespace disk cache holds a copy of the variables of all files its file imports, directly or through resources, although the restore replaces them at once. On a project of 121 files whose resources define many variables, the cache grows from 1.8 MB to 106 MB, the first analysis takes twice as long and the restore from the cache three times as long as on the legacy path, while the analysis itself costs about the same. `semantic-model-switchover` would make this the default, and its budget allows at most 500 KB of semantic model per file.

## What Changes

- The cache entry of a file keeps the semantic model without its file-level variable scope and without its position indexes. The restore already rebuilds both: it gives the model the variable scope of the restored namespace and builds the indexes again.
- A restored semantic model looks up the variables of the imports in the variable scope of the restored namespace, as a fresh analysis does.
- Nothing changes on the legacy path, in the analysis or for a model that is not restored from the cache.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `namespace-cache`: the cache entry of a file does not grow with the variables of its imports that the file does not use, and a restored semantic model finds the variables of its imports.

## Impact

- **Code**: `packages/robot/src/robotcode/robot/diagnostics/semantic_analyzer/model.py` (`SemanticModel` keeps its variable scope and indexes out of its pickled state). `Namespace.from_data` in `namespace.py` stays as it is; it already sets the variable scope and builds the indexes.
- **Tests**: the restore tests in `tests/robotcode/language_server/robotframework/parts/test_namespace_cache_restore.py`.
- **Cache**: smaller namespace entries; the `.robotcode_cache` directories in the repository are deleted once after the implementation.
- **Plans**: `semantic-model-switchover` gets a model size per file within the budget of its Level-E benchmarks (task 1.3).
- Not breaking.
