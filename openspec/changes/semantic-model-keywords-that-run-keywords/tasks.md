# Tasks: semantic-model-keywords-that-run-keywords

## 1. Plans of other changes

- [x] 1.1 Carry design D3 into `semantic-model-feature-tests` and `semantic-model-keyword-arguments`. Verify with `openspec validate <change> --strict` for both, and with a search for `RK1`, `regist` and `args_to_process` in both that finds only descriptions of Robot Framework's own behavior and mentions of this change

## 2. Keywords that run keywords

- [x] 2.1 Remove the register handling as in design D1: `REGISTERED` in `semantic_analyzer/run_keyword.py` and its branch in `_analyze_run_keyword`; `is_registered_run_keyword`, `args_to_process`, `get_args_to_process` and the `RUN_KW_REGISTER` import in `library_doc.py`; the `resolve_variables_until` parameter of `ArgumentSpec.resolve` and the arguments that pass `args_to_process`; and the tests of design D2. Delete the `.robotcode_cache` directories in the repository once, after `lsof +D` shows no process using them. Verify with a search for `RUN_KW_REGISTER`, `args_to_process` and `resolve_variables_until` in `packages/` and `tests/` that finds nothing, and with the analyzer, inlay hint and completion tests green
- [x] 2.2 Add `test_keywords_that_run_keywords_rules.py` (design D2) with one test per scenario of the spec `keywords-that-run-keywords`, except those of "Arguments that Robot Framework passes unresolved" (2.3). The tests of "Registered keywords run no keyword" and "BuiltIn keywords that run no keyword" pass with 2.1 and fail without it (only 2.1 reverted for the check). The others are green on both states. All are green on every Robot Framework version with `hatch run test:test`
- [x] 2.3 Add the name list and the `KeywordDoc` method of design D4 and use the method in all seven `resolve_named` decisions. Add the tests of "Arguments that Robot Framework passes unresolved" on both paths (design D2). They pass with the change and fail without it (only the change reverted for the check): "Library argument with the name of a parameter" on every version, "Value in the form of a named argument" before Robot Framework 7.4. All are green on every version with `hatch run test:test`
- [x] 2.4 Update `dev-docs/semantic-model.md`: two layers instead of three (module tree, "Proposed Detection Strategy", the dispatcher example). Also fix the sentence on the current approach that says the legacy path checks `RUN_KW_REGISTER.is_run_keyword()`: it uses only the name lists. Verify with a search for `REGISTERED`, `is_registered_run_keyword` and `RUN_KW_REGISTER.is_run_keyword`, which finds nothing

## 3. Final check

- [x] 3.1 `hatch run test:test` green on all Robot Framework versions, `hatch run lint:all` clean, `openspec validate semantic-model-keywords-that-run-keywords --strict` passes. `robotcode analyze code` with the model on, on a suite with `Log Many`, `Comment`, `Create Dictionary`, `Set Variable If`, `Import Library` and a keyword that a library registers, reports no `KeywordNotFound` for them on Robot Framework 7.3 and 7.5, and no error for `Import Library    Greeter.py    name=Bob` with the model on or off
