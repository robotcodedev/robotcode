# Design: analyze-code-reads-selected-files

## Context

`CodeAnalyzer.collect_documents` (`packages/analyze/src/robotcode/analyze/code/code_analyzer.py`) goes over the files that each language handler finds in the workspace folder (`collect_workspace_folder_files`). For each file it calls `workspace.documents.get_or_open_document(file)`, which reads the file. Only then does it check the document's path against the given paths (`path_is_relative_to`) and the `--filter` patterns (`IgnoreSpec.matches`), and it drops the documents that do not match. The dropped documents stay open in the documents manager, with their text, until the run ends.

Both checks only need the path. `normalized_path(file)` is the path that `normalized_path(document.uri.to_path())` gives today.

Measured on 2026-12-12 on the maintainer's project (44,000 Robot Framework files), on a subtree of 718 files, with a prototype that checks before it opens:
- run 18.5 → 8.2 s;
- peak memory 816 → 206 MB;
- identical diagnostics.

What a run does with the documents does not depend on the dropped ones:
- `analyze_document` and `collect_diagnostics` get only the collected documents.
- A selected file opens the files it imports itself, through the imports manager.
- The unused checks (`--collect-unused`) look up references in the project index (`ProjectIndex`, in memory, one per workspace folder). Only analyzed namespaces fill it, never a document that is only open. So with paths, only the uses in the selected files count: a keyword in `resources/common.resource` that only `tests/area_b/b.robot` calls is reported as `KeywordNotUsed` by `analyze code --collect-unused resources` (checked on 2026-12-13). Reading the other files, as today, does not help, because they are not analyzed.

## Goals / Non-Goals

**Goals:**
- A run with paths or `--filter` reads only the selected files and their imports (spec `code-analysis-file-selection`).
- With the unused checks on, such a run counts the uses in every file and reports only the selected files.

**Non-Goals:**
- No change to which files are selected, to the diagnostics other than the unused checks, or to a run without paths and filters.
- The workspace folder is still walked as a whole. Walking only the given paths would have to apply the ignore files and the excludes from the folder root itself, which `iter_files` does now. The walk costs little compared to reading the files.
- No change to the language server.

## Decisions

### D1: Check the path before opening

`collect_documents` computes `normalized_path(file)` and checks it against the paths and the filter. Only a file that passes is opened with `get_or_open_document`. The counter of files found in the folder stays where it is, so the verbose output keeps both numbers. Errors while reading are still reported per file, now only for selected files.

Alternative: close the documents that do not match right after opening. Rejected: the files would still be read, and that is most of the cost.

### D2: Tests with a real analyzer

`tests/robotcode/analyze/code/test_code_analyzer_file_selection.py` has one test per scenario of the spec, for the unused checks with `collect_unused=True`. Each test writes a project with `write_project` and runs a real `CodeAnalyzer` with paths or filter patterns, as `test_code_analyzer_cache_imports.py` does. A file counts as read when the workspace's documents manager holds a document for it after the run, because `collect_documents` and the imports manager open every file they read there. The tests check the files reported, the documents held, and for the import the absence of `KeywordNotFound`.

- The existing tests of `TestCollectDocumentsPathFilter`, which check which files are collected, stay as they are.
- "Run on one folder" and "Filter pattern" fail without D1. "Imported resource outside the path" passes with and without it: it guards that the selection does not cut imports off.
- "Keyword used only outside the paths" fails without D3. "Diagnostics of files outside the paths" and "Keyword that no file uses" pass with and without it: they guard that D3 reports only the selection and still finds unused keywords.

### D3: With the unused checks on, analyze everything and report the selection

`run` collects two lists per workspace folder: the selected documents, and the documents to analyze. Without the unused checks, or without paths and filters, both are the selected documents. With the unused checks and paths or filters, the documents to analyze are all files of the folder, collected without paths and filters.

- The pass "Analyzing Documents" goes over the documents to analyze, so the project index holds the uses of every file. Its reports are yielded only for selected documents.
- The pass "Collecting Diagnostics" goes over the selected documents only. The count of analyzed files in the result comes from this pass, so it stays the number of selected files.
- Such a run reads and analyzes the whole project, with the namespace cache like any full run.

Alternative: analyze everything in every run with paths, and let the paths filter only the output. Rejected by the maintainer: a run on a part of the project without the unused checks stays fast.
Alternative: count the uses from the namespace cache without analyzing. Rejected: the cache holds the namespaces of earlier runs, which can be missing or outdated, and the project index is filled only by analysis.

## Risks / Trade-offs

- [A run with the unused checks and paths costs a full run, on a large project minutes] → It is the price of correct unused checks. The output says nothing about it. A run without the unused checks stays as fast as D1 makes it. Not measured: how long a warm full run takes on the maintainer's project.
- [A file that is not selected and not imported is no longer read, so a read error in it is no longer reported] → Such a file is not analyzed either, and the error would also show when that file is analyzed.
