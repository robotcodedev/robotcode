# Design: semantic-model-keywords-that-run-keywords

## Context

`_analyze_run_keyword` in `semantic_analyzer/analyzer.py` decides which arguments of a call are inner keywords:

1. BuiltIn's Run Keyword variants (`KeywordDoc.is_any_run_keyword()`, the name lists in `library_doc.py`) go to `_analyze_hardcoded_run_keyword` first, on every version. That code splits `ELSE`/`ELSE IF` and `AND` and knows the number of condition arguments.
2. Otherwise `get_keyword_argument_strategy` (`semantic_analyzer/run_keyword.py`) picks a layer:
   - `TYPE_HINTS`: a parameter has `ArgumentInfo.is_keyword_name` or `is_keyword_argument` set.
   - `REGISTERED`: `KeywordDoc.is_registered_run_keyword`, which comes from `RUN_KW_REGISTER.is_run_keyword()`. The argument at `args_to_process` is taken as the inner keyword.
   - `HARDCODED`: the name lists again. The dispatcher never reaches it, because step 1 handles these keywords already.

What the review found:
- `robot.api.types` with `KeywordName` and `KeywordArgument` exists from Robot Framework 7.4. `ArgumentInfo` sets the two flags only from 7.4 on (`_is_keyword_name_type` in `library_doc.py`), so the type layer is already limited to 7.4. BuiltIn types all its Run Keyword variants from 7.4 on, plus `Keyword Should Exist` with `KeywordName` alone.
- `run_keyword_variant(resolve, dry_run)` in BuiltIn only calls `RUN_KW_REGISTER.register_run_keyword`. The 18 BuiltIn keywords listed in the proposal are registered and run no keyword.
- The docstring of `register_run_keyword` (7.5) says that the API will change (robotframework#2190). It lists "keyword has some need to not resolve variables in arguments" as a main use case. `_RunKeywordRegister.register_run_keyword` calls itself a deprecated API.
- The legacy path (`NamespaceAnalyzer`, `ModelHelper`) uses only the name lists. `is_registered_run_keyword` has no other reader than the `REGISTERED` layer.
- `args_to_process` goes as `resolve_variables_until` into `ArgumentSpec.resolve`, on both paths (`analyzer.py` twice, `namespace_analyzer.py` twice, `inlay_hint.py` twice, `completion.py`). Every call passes `variables=None`. Robot Framework's `VariableReplacer` uses the number only when variables are given, in 5.0, 6.1 and 7.5 alike. So the number has no effect.
- How named arguments are resolved is decided by the name lists: `resolve_named=not result.is_any_run_keyword()`. The register plays no part in it.

## Goals / Non-Goals

**Goals:**
- Only BuiltIn's variants and keyword-typed parameters make a keyword run keywords (spec `keywords-that-run-keywords`).
- RobotCode no longer reads Robot Framework's run-keyword register.

**Non-Goals:**
- On the legacy path, no change in behavior except the named arguments of D4. It also changes where it passes `args_to_process`.
- No change to the type layer and the lists of the Run Keyword variants. That includes a `KeywordName` parameter without `KeywordArgument`: the maintainer decided it stays as it is.
- The unreachable `HARDCODED` value of `get_keyword_argument_strategy` stays; tidying the module is not part of this change.

## Decisions

### D1: The register handling goes

- `KeywordArgumentStrategy.REGISTERED`, its check in `get_keyword_argument_strategy` and its branch in `_analyze_run_keyword` are removed. The docstrings of `run_keyword.py` name the two layers that are left.
- In `library_doc.py`, these go: `KeywordDoc.is_registered_run_keyword` and `KeywordDoc.args_to_process` with their assignments, `get_args_to_process`, and the import of `RUN_KW_REGISTER`.
- The `resolve_variables_until` parameter of `ArgumentSpec.resolve` goes with its last caller. So do the arguments that pass `args_to_process` in `analyzer.py`, `namespace_analyzer.py`, `inlay_hint.py` and `completion.py`. Without variables, the argument check gives the same results as before.
- Why, as the maintainer decided: the register is not a stable public API of Robot Framework, and its behavior is not well defined. Libraries say which arguments are keywords with `KeywordName` and `KeywordArgument`. For BuiltIn's variants, RobotCode has its own implementation.
- Alternative: keep the register for libraries other than BuiltIn, as RK1 of `semantic-model-feature-tests` planned. Rejected: libraries register keywords to get their arguments unresolved as well, so the register does not say whether a keyword runs keywords.
- Alternative: keep `args_to_process` as data for the named-argument rule of `semantic-model-keyword-arguments`. Rejected by the maintainer: the named-argument rule follows BuiltIn's name lists instead (D4).

### D2: Tests through the language server

`tests/robotcode/language_server/robotframework/parts/test_keywords_that_run_keywords_rules.py` has one test per scenario of the spec. The server runs on a workspace of its own with the model switched on in `robot.toml`, as in `test_semantic_model_availability.py` (`language_server(root, robot_toml_analysis=WorkspaceAnalysisConfig(semantic_model=True))`). Each test writes its suite and any Python library into a directory of its own and reads the diagnostics of the suite's namespace. The scenarios for Robot Framework 7.4 and newer are skipped on older versions. The library that registers its keyword calls `register_run_keyword` from `robot.libraries.BuiltIn`. The tests of "Arguments that Robot Framework passes unresolved" also run on the legacy path, on a second server of the module with the model off.

- `semantic-model-feature-tests` planned this module for RK1 on its shared server, which does not exist yet. This change comes first and brings its own server; feature-tests drops the module from its list.
- Some tests go with the layer: in `test_run_keyword.py`, `TestLayer2RegisteredRunKeyword`, `test_type_hints_beat_registered` and `test_registered_beats_hardcoded`. `_make_kw` loses its `is_registered_run_keyword` parameter, and `_builtin_kw` in `test_run_keyword_integration.py` loses `args_to_process`. No test checks that the register is no longer read.

### D3: Plans of other changes

- **`semantic-model-feature-tests`**: RK1 moves here. It loses these parts:
  - the capability `keywords-that-run-keywords` (proposal and spec delta);
  - the diagnostics bullet and the count of 29 regressions in the proposal;
  - the RK1 row in D4, RK1 in the order of fixes, the module in D1, and task 3.1.

  The note in D7 for `semantic-model-keyword-arguments` names this change. That the Level-D fixture compares diagnostics on both paths stays.
- **`semantic-model-keyword-arguments`**: registered keywords are no longer a case of their own:
  - **Inner calls:** they get none. That changes the description of inner calls in the context and D6. It also removes "a run keyword another library registers" from the requirement for keywords that run other keywords in its `semantic-highlighting` delta, and the scenario "Registered run keyword" with its test in task 4.1.
  - **Named arguments:** the rule "no own argument of a registered run keyword counts as named" becomes "of a keyword on one of the two BuiltIn name lists" (D4). That changes the context, D2, the table row of IH7 and SH6, D6, task 2.1 and the requirements in its `inlay-hints`, `signature-help` and `semantic-highlighting` deltas.
- Each plan passes `openspec validate --strict` afterwards.

### D4: Named arguments of the 18 BuiltIn keywords

Robot Framework resolves no named arguments for registered keywords (`resolve_named=resolve_args_until is None` in 7.5). RobotCode leaves them unresolved only for the Run Keyword variants (`resolve_named=not ….is_any_run_keyword()`). For the other 18 BuiltIn keywords it resolves them, which is wrong where an argument's name is also one of the keyword's parameters. One example is `Import Library    Greeter.py    name=Bob`, which gives "got multiple values for argument 'name'" while `robot` passes. The same holds for `Set Test Variable    ${x}    name=foo` up to Robot Framework 7.3; from 7.4 on, `name` is positional-only.

- A list of the 18 names goes into `library_doc.py`, next to the lists of the Run Keyword variants. A `KeywordDoc` method is true for a BuiltIn keyword on either list.
- The `resolve_named` decisions use that method instead of `is_any_run_keyword()`. There are seven: two in `analyzer.py`, two in `namespace_analyzer.py`, two in `inlay_hint.py` and one in `completion.py`. Inlay hints and completion follow the same rule as the argument check.
- The list is the same in Robot Framework 5.0, 6.1, 7.0 and 7.5: all BuiltIn keywords that `run_keyword_variant` registers and that are not Run Keyword variants.
- Both paths, as the maintainer decided: the false error affects every user today, and the legacy path stays the default until `semantic-model-switchover`.
- Alternative: leave it to `semantic-model-keyword-arguments`. Rejected by the maintainer; the false error would stay until after the cleanup.

## Risks / Trade-offs

- [A library registers a keyword that does run keywords and has no types] → On the model path its inner keyword is no longer checked, as on the legacy path. From 7.4 on, the library can type its parameters.
- [A future Robot Framework version registers another BuiltIn keyword] → The list in D4 has to grow with it, as the lists of the Run Keyword variants do.
- [The library documentation cache stores `KeywordDoc` without the removed fields] → Each RobotCode version has its own cache. The `.robotcode_cache` directories in the repository are deleted once after the change.
