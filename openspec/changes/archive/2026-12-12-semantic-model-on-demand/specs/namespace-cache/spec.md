# Spec Delta

## REMOVED Requirements

### Requirement: A restored semantic model refers to the keywords and imports of the restored namespace
**Reason**: The namespace cache stores no semantic model any more (capability `semantic-model-availability`), so no restored namespace has one; the file is analyzed again with the model when a feature asks for it.
**Migration**: None for users; what the features answer after a restart is pinned by "Features of a file opened after a restart answer as for a fresh analysis".

### Requirement: A restored semantic model finds the variables of the imports
**Reason**: The namespace cache stores no semantic model any more, so no restored model needs the variables of the imports; the model built on request gets them from its own analysis.
**Migration**: None for users; the debug expression of a variable from an imported resource file after a restart is pinned by "Features of a file opened after a restart answer as for a fresh analysis".

## ADDED Requirements

### Requirement: Features of a file opened after a restart answer as for a fresh analysis

With the semantic-model analysis path enabled, the features of a file whose namespace was restored from the namespace disk cache SHALL answer as for a fresh analysis of the same file state, also after the file is opened in the editor with unchanged text.

#### Scenario: BuiltIn keyword after a restart

- **WHEN** a suite calls `Log`, its namespace is restored from the cache with the semantic-model path enabled, and the suite is then opened in the editor without changes
- **THEN** the documentation target at `Log` is `BuiltIn` with the keyword `Log`, as for a fresh analysis

#### Scenario: Library import and a call with its prefix

- **WHEN** a suite imports `Collections` and calls `Collections.Append To List`, and its namespace is restored from the cache with the semantic-model path enabled
- **THEN** the documentation targets at the import and at the call are those of a fresh analysis

#### Scenario: Variable of a resource file after a restart

- **WHEN** a suite uses `${FROM_RESOURCE}`, which an imported resource file defines, its namespace is restored from the cache with the semantic-model path enabled, and the suite is then opened in the editor without changes
- **THEN** the debug expression at `FROM_RESOURCE` is `${FROM_RESOURCE}`, as for a fresh analysis
