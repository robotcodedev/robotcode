# semantic-model-availability Specification

## Purpose

Defines which documents keep a semantic model when the semantic-model analysis path is enabled, how a feature gets the model of a document that has none, and that the namespace disk cache stores no model, so that only the documents whose features read the model pay for keeping it.

## Requirements

### Requirement: Documents open in the editor keep their semantic model

With the semantic-model analysis path enabled, the namespace of a document open in the editor SHALL keep the semantic model of its analysis, also after each edit, so that its features need no further analysis.

#### Scenario: Features after opening

- **WHEN** a suite is opened in the editor and analyzed, and then its semantic tokens and inlay hints are requested
- **THEN** the suite is analyzed once, and both features answer from the model of that analysis

#### Scenario: Request during the analysis after an edit

- **WHEN** a suite open in the editor is edited, and its semantic tokens are requested while its new analysis is still running
- **THEN** the suite is analyzed once for that edit, and the tokens come from that analysis

### Requirement: Other documents keep no semantic model

With the semantic-model analysis path enabled, the namespace of a document that is not open in the editor SHALL NOT keep its semantic model after the analysis. Its diagnostics, references and definitions SHALL be those of the analysis with the model.

#### Scenario: Analysis of a project

- **WHEN** `robotcode analyze code` analyzes a project with the semantic-model path enabled
- **THEN** it reports the same diagnostics as with every model kept, and no analyzed file keeps its model

### Requirement: A feature gets the model of a document without one

When a feature needs the semantic model of a document whose namespace has none, the document SHALL be analyzed again with the model, and the feature SHALL answer as for a document that kept its model. That model SHALL be kept until the document or one of its imports changes; the namespace of the document SHALL NOT get it, so that its diagnostics, references and the namespace cache are not touched.

#### Scenario: Document that is not open

- **WHEN** inlay hints are requested for a suite that is not open in the editor
- **THEN** the suite is analyzed with the model, and the hints are those of a suite that is open

#### Scenario: Second request

- **WHEN** inlay hints are requested twice for a suite that is not open in the editor, without changes in between
- **THEN** the suite is analyzed with the model once

### Requirement: Closing a document drops its semantic model

When a document is closed in the editor, its namespace SHALL drop the semantic model, and a model built on request for the document SHALL be dropped as well; a feature that asks for it afterwards gets it built again.

#### Scenario: Feature after closing

- **WHEN** a suite is opened in the editor and analyzed, then closed, and then its inlay hints are requested
- **THEN** the suite is analyzed again with the model

### Requirement: The namespace cache stores no semantic model

The namespace disk cache SHALL NOT store a semantic model. A namespace restored from the cache SHALL get one only when a feature asks for it.

#### Scenario: File opened after a restart

- **WHEN** the namespace of a suite was restored from the cache, the suite is opened in the editor without changes, and its semantic tokens are requested
- **THEN** the suite is analyzed once with the model, and the tokens are those of a fresh analysis
