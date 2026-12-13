# Proposal: semantic-model-keywords-that-run-keywords

## Why

With the semantic model on, the analysis takes every keyword in Robot Framework's run-keyword register as a keyword that runs another keyword. BuiltIn puts 18 keywords there only so that their arguments are passed unresolved (`run_keyword_variant`). Among them are `Log Many`, `Comment`, `Create Dictionary`, `Set Variable If`, `Import Library` and the `Set … Variable` keywords. Their arguments are then reported as `KeywordNotFound`, on every Robot Framework version (checked on 7.3, 7.4 and 7.5; the legacy path reports none). Libraries that call `register_run_keyword` get the same false errors.

The register does not say whether a keyword runs keywords. Robot Framework documents `register_run_keyword` as an API that will change, and its register as deprecated. It names "not resolving variables" as a use case of its own. For libraries, Robot Framework 7.4 introduced the types `KeywordName` and `KeywordArgument`, which say which arguments are keywords. For BuiltIn's Run Keyword variants, RobotCode has its own implementation.

## What Changes

- On the semantic-model path, an argument is the name of a keyword to run only:
  - for BuiltIn's Run Keyword variants, on every Robot Framework version, as on the legacy path;
  - from Robot Framework 7.4 on, for a parameter typed `KeywordName`, in any library.
- RobotCode no longer reads the run-keyword register at all:
  - the false `KeywordNotFound` for BuiltIn's registered keywords and for other libraries' registered keywords goes away;
  - a library keyword that is only registered, without these types, gets no check of its inner keyword on the model path, as on the legacy path;
  - the number of arguments to resolve that the register gives, passed when the arguments of a call are checked, goes on both paths. It has no effect today, because the checks pass no variables and Robot Framework uses the number only with variables.
- Robot Framework resolves no named arguments for the 18 BuiltIn keywords, just as for the Run Keyword variants. RobotCode now does the same, through a name list of its own next to that of the Run Keyword variants, on both paths. This removes a false error, for example "got multiple values for argument 'name'":
  - for `Import Library    Greeter.py    name=Bob`, when the library takes `name`;
  - for `Set Test Variable    ${x}    name=foo` before Robot Framework 7.4.
- A `KeywordName` parameter without a following `KeywordArgument` parameter, such as that of `Keyword Should Exist`, stays as it is: its keyword is looked up and reported when it is not found, but no arguments are checked.
- This change takes over RK1 and the capability `keywords-that-run-keywords` from `semantic-model-feature-tests`. In `semantic-model-keyword-arguments`, registered keywords no longer get inner calls, and the named-argument rule follows the two name lists.

## Capabilities

### New Capabilities

- `keywords-that-run-keywords`: which arguments the analysis takes as names of keywords to run, and which keywords run none.

### Modified Capabilities

_None._

## Impact

- **Code**:
  - the `SemanticAnalyzer` (`semantic_analyzer/run_keyword.py`, `_analyze_run_keyword` in `analyzer.py`);
  - `library_doc.py`: `KeywordDoc.is_registered_run_keyword`, `KeywordDoc.args_to_process`, the import of the register, and the `resolve_variables_until` parameter of `ArgumentSpec.resolve`;
  - the calls that pass `args_to_process` in `analyzer.py`, `namespace_analyzer.py`, `inlay_hint.py` and `completion.py`;
  - a list of the 18 BuiltIn keywords in `library_doc.py`, used wherever these files decide whether named arguments are resolved.

  The legacy path changes only in these calls. Its one change in behavior is that the false error for named arguments goes.
- **Tests**: a new rules module next to the language server parts. The unit tests of the register layer in `test_run_keyword.py` go, and the `args_to_process` parameter in `test_run_keyword_integration.py` goes too.
- **Plans**: `semantic-model-feature-tests` loses RK1, its task 3.1 and its delta of `keywords-that-run-keywords`. In `semantic-model-keyword-arguments`, registered keywords get no inner calls, and its rule for named arguments follows the two name lists.
- **Docs**: the layers in `dev-docs/semantic-model.md`.
- Not breaking.
