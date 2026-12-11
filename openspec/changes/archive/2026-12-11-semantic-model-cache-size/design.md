# Design: semantic-model-cache-size

## Context

See proposal.md for the motivation. The namespace disk cache stores `pickle.dumps(namespace.to_data())` per file (`DataCache.save_entry`). `NamespaceData.semantic_model` is the live `SemanticModel`, so pickle walks all of it:
- `file_scope`, the `VariableScope` of the file with the variables of all its imports. On the #632 project these are about 3,000 `VariableDefinition`s per file, each with its tokens and its value;
- the four position indexes (`_line_index`, `_definition_index`, `_block_line_index`, `_legacy_definition_index`), which point to statements that are pickled anyway.

`Namespace.from_data` overwrites `semantic_model.file_scope` with the scope it rebuilds from the restored imports and then calls `build_index()`, before `resolve_references()`. The pickled scope and indexes are never read. On the legacy path `NamespaceData` keeps only the variable definitions the file references, as `stable_id` references.

`SemanticModel` is a `@dataclass(slots=True)` without a `__getstate__` of its own, so pickle stores the default state of a slotted object, the values of all its slots. On unpickling, pickle sets the slots from that state without calling `__init__`; a slot missing from it stays unset. The statements in `nodes.py` already have a `__getstate__` and a `__setstate__` of their own, built on `_slot_values` and `_set_slot_values`.

Measured with CPU time on the project of `playground/issue-632/gen632.py` (121 files, Robot Framework 7.5):

| | Legacy | Model | Model without scope and indexes |
|---|---|---|---|
| First analysis | 15.1 s | 32.0 s | 15.8 s |
| Restore from the cache | 7.5 s | 23.6 s | 8.6 s |
| Namespace entries | 1.8 MB | 106 MB | 6.5 MB |

`pickle.dumps` takes 11.4 s instead of 0.17 s, `pickle.loads` 9.1 s instead of 0.11 s. In the restore run the import resolution also takes twice as long, most likely because the many extra objects keep the garbage collector busy; without the scope it takes as long as on the legacy path. The analysis itself costs about the same on both paths.

## Goals / Non-Goals

**Goals:**
- The cache entry of a file holds only what the restore reads from it.
- A restored model is the same as before: the restore gives it its scope and indexes.

**Non-Goals:**
- No change to `Namespace.to_data`, `Namespace.from_data` or `NamespaceData`; the other fields already keep heavy objects as references.
- No change to how a `VariableDefinition` is pickled. The model keeps the definitions of its own blocks, and `NamespaceData` the referenced ones, as on the legacy path.
- No change to the analysis, to a model that is not restored, or to the legacy path.
- No Level-E benchmark; that is task 1.3 of `semantic-model-switchover`.

## Decisions

### D1: `SemanticModel.__getstate__` empties the scope and the indexes

`SemanticModel` gets a `__getstate__` that returns the values of its slots with `file_scope` set to `None` and the four indexes set to empty containers, and a `__setstate__` that sets them again. Both use `_slot_values` and `_set_slot_values` of `nodes.py`, as the statements do. The model in memory keeps all its fields; only the pickled copy is smaller.

- **Empty values, not missing keys:** a slot left out of the state stays unset after unpickling, and reading it raises `AttributeError`. With `None` and empty containers the restored model looks like a new `SemanticModel` until `from_data` fills it.
- **No `object.__getstate__`:** Python 3.10 has none, so the state is built from the slots, as in `nodes.py`.

*Alternatives considered:*
- Clear the fields in `Namespace.to_data`: it would have to change the live model, which the open document keeps using, or copy it first.
- Store the scope as `stable_id` references, as `NamespaceData` does for referenced variables: `from_data` rebuilds the scope from the imports anyway, so nothing would read them.

### D2: The restore stays as it is

`from_data` already sets `file_scope` to the rebuilt scope and builds the indexes before it resolves the references. Until now a pickled copy of the scope hid a missing assignment; after this change a restored model without that assignment would find no variable of its file or its imports. The restore test of D3 therefore checks that the restored model finds a variable of an imported resource.

### D3: Tests in `test_namespace_cache_restore.py`

Both scenarios of the spec become tests next to `test_restored_semantic_model_refers_to_the_restored_keywords_and_imports`, with a temporary project from `write_project`, the model switched on and the documents closed through `_close_project`:
- **Size:** the suite is analyzed twice, once with a resource of 10 variables and once with 1,000, each with an empty cache. The test compares the size of what the cache stores for the suite, `pickle.dumps(namespace.to_data(), protocol=pickle.HIGHEST_PROTOCOL)`. Before the change, the 990 extra definitions make the second entry several hundred KB larger.
- **Restore:** the suite uses `${FROM_RESOURCE}` from its resource. The test takes the debug expression at the variable from the fresh analysis, closes the project, opens the suite again with unchanged text and takes it from the restored namespace, through `robot_debugging_utils._get_evaluatable_expression` as `test_inline_value_model.py` does. Both are `${FROM_RESOURCE}`, and `Namespace.from_data` ran for the suite.

## Risks / Trade-offs

- **[Code reads the scope or an index of an unpickled model before `from_data` fills it]** → Only `from_data` unpickles a `NamespaceData`. The tests that pickle a model directly (`test_serialization.py`, `test_parent_pointers_survive_pickle`) read statements and parent pointers, not the scope or the indexes. The full matrix runs after the change.
- **[The model path stays a little slower]** → The prototype was 5 % slower than the legacy path on the first analysis and 15 % on the restore; the rest is the model tree itself, which the restore needs.

## Migration Plan

Nothing to migrate: each RobotCode version gets its own cache. After the implementation, the `.robotcode_cache` directories in the repository are deleted once, after `lsof +D` shows that no process has them open.
