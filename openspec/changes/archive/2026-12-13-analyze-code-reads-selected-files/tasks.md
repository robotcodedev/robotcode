# Tasks: analyze-code-reads-selected-files

## 1. Read only the selected files

- [x] 1.1 Check the path of each file against the paths and the filter before opening it in `CodeAnalyzer.collect_documents` (design D1). Verify with `tests/robotcode/analyze/code/test_code_analyzer.py` green, `TestCollectDocumentsPathFilter` unchanged
- [x] 1.2 Add `test_code_analyzer_file_selection.py` with one test per scenario of the spec `code-analysis-file-selection` (design D2). "Run on one folder" and "Filter pattern" pass with 1.1 and fail without it (only 1.1 reverted for the check); "Imported resource outside the path" passes on both states. All are green on every Robot Framework version with `hatch run test:test`

## 2. Unused checks see every use

- [x] 2.1 With the unused checks on and paths or filters, analyze every file of the folder and report only the selected ones (design D3). Add the tests of "Unused checks see every use" to `test_code_analyzer_file_selection.py`. "Keyword used only outside the paths" passes with the change and fails without it (only the change reverted for the check); the other two pass on both states. All are green on every Robot Framework version with `hatch run test:test`

## 3. Final check

- [x] 3.1 `hatch run test:test` green on all Robot Framework versions, `hatch run lint:all` clean, `openspec validate analyze-code-reads-selected-files --strict` passes. On the maintainer's large project, on a quiet machine and only after the maintainer gives the go, a run of `robotcode analyze code` on one folder without the unused checks needs less time and memory than before the change and reports the same diagnostics
