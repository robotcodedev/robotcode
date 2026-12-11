# Spec Delta

## ADDED Requirements

### Requirement: A cached namespace does not grow with the unused variables of its imports

With the semantic-model analysis path enabled, the namespace disk cache entry of a file SHALL NOT grow with the variables that its imports define, directly or through other resource files, as long as the file does not use them.

#### Scenario: Resource file with more variables

- **WHEN** a suite imports a resource file whose Variables section grows from 10 to 1,000 variables that the suite does not use, and the suite is analyzed with an empty cache before and after
- **THEN** the namespace cache entry of the suite grows by less than 10 KB

### Requirement: A restored semantic model finds the variables of the imports

With the semantic-model analysis path enabled, a namespace restored from the namespace disk cache SHALL give its semantic model the variables of its imports, so that the features that look up variables in the model answer as for a fresh analysis.

#### Scenario: Variable of a resource file after a restart

- **WHEN** a suite uses `${FROM_RESOURCE}`, which an imported resource file defines, its namespace is restored from the cache with the semantic-model path enabled, and the suite is then opened in the editor without changes
- **THEN** the debug expression at `FROM_RESOURCE` is `${FROM_RESOURCE}`, as for a fresh analysis
