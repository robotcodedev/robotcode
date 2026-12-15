# keywords-that-run-keywords Specification

## Purpose

Some keywords run other keywords: an argument names the keyword to run, and the analysis looks it up like a keyword call. The rules say which arguments the analysis takes as keyword names, and how it treats the arguments of BuiltIn keywords that Robot Framework passes unresolved. They hold for the semantic-model analysis path, the default from `semantic-model-switchover` on; the rule for named arguments also holds for the legacy path.

## Requirements

### Requirement: Keywords that run keywords

The analysis SHALL take an argument as the name of a keyword to run only in two cases. The first is BuiltIn's Run Keyword variants, on every Robot Framework version. The second, from Robot Framework 7.4 on, is a parameter of a keyword of any library that is typed `KeywordName`. Arguments in parameters typed `KeywordArgument` after it SHALL be the arguments of the named keyword.

#### Scenario: Keyword that runs a keyword
- **WHEN** a test contains `Run Keyword    Unknown Inner`
- **THEN** the analysis reports `KeywordNotFound` for `Unknown Inner`

#### Scenario: Keyword-typed arguments of a library keyword
- **WHEN** a library keyword `Run It` takes `name: KeywordName, *args: KeywordArgument` and a test contains `Run It    Unknown Inner`, on Robot Framework 7.4 or newer
- **THEN** the analysis reports `KeywordNotFound` for `Unknown Inner`

### Requirement: Registered keywords run no keyword

A keyword that a library registers in Robot Framework's run-keyword register SHALL NOT be a keyword that runs keywords because of that. The analysis SHALL NOT look up any of its arguments as a keyword unless its parameters are typed as in "Keywords that run keywords".

#### Scenario: Library keyword registered as a run keyword
- **WHEN** a library registers its keyword `Log Values`, which takes `*values`, as a run keyword, and a test contains `Log Values    first    second`
- **THEN** the analysis reports no `KeywordNotFound` for it

### Requirement: BuiltIn keywords that run no keyword

Robot Framework registers some BuiltIn keywords only so that it passes their arguments unresolved. The analysis SHALL treat them as keywords that run no keyword and SHALL NOT look up any of their arguments as a keyword. Among them are `Log Many`, `Comment`, `Create Dictionary`, `Set Variable If`, `Pass Execution If`, `Return From Keyword`, `Return From Keyword If`, the keywords that set, get or check variables by name, and `Import Library`, `Import Resource` and `Import Variables`.

#### Scenario: Log Many and Comment
- **WHEN** a test contains `Log Many    hello    world` and `Comment    some text`
- **THEN** the analysis reports no `KeywordNotFound` for them

#### Scenario: Variable name in escaped form
- **WHEN** a test contains `Set Test Variable    \${y}    2` and `Variable Should Not Exist    \${z}`
- **THEN** the analysis reports no `KeywordNotFound` for them

#### Scenario: Dictionary and conditional value
- **WHEN** a test contains `${d}=    Create Dictionary    a=1` and `${w}=    Set Variable If    ${TRUE}    a    b`
- **THEN** the analysis reports no `KeywordNotFound` for them

#### Scenario: Import at run time
- **WHEN** a test contains `Import Library    Collections`
- **THEN** the analysis reports no `KeywordNotFound` for it

### Requirement: Arguments that Robot Framework passes unresolved

For BuiltIn's Run Keyword variants and the keywords of "BuiltIn keywords that run no keyword", the analysis SHALL take no argument as a named argument, on both analysis paths. An argument in the form `name=value` SHALL count as a positional argument, as Robot Framework passes it.

#### Scenario: Library argument with the name of a parameter
- **WHEN** a library `Greeter.py` takes an argument `name` and a test contains `Import Library    Greeter.py    name=Bob`
- **THEN** the analysis reports no error for the arguments of `Import Library`

#### Scenario: Value in the form of a named argument
- **WHEN** a test contains `Set Test Variable    ${x}    name=foo`
- **THEN** the analysis reports no error for the arguments of `Set Test Variable`

### Requirement: Keyword name without keyword arguments

From Robot Framework 7.4 on, a parameter typed `KeywordName` that no parameter typed `KeywordArgument` follows SHALL name a keyword that is looked up and reported when it is not found. The arguments after it SHALL belong to the outer keyword and SHALL NOT be checked against the named keyword.

#### Scenario: Keyword Should Exist with an unknown keyword
- **WHEN** a test contains `Keyword Should Exist    Unknown Inner`, on Robot Framework 7.4 or newer
- **THEN** the analysis reports `KeywordNotFound` for `Unknown Inner`

#### Scenario: Keyword Should Exist with a message
- **WHEN** a test contains `Keyword Should Exist    No Operation    custom message`, on Robot Framework 7.4 or newer
- **THEN** the analysis reports no error for it
