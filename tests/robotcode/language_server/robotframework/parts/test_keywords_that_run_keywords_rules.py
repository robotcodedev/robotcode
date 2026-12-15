"""Which arguments the analysis takes as names of keywords to run (spec `keywords-that-run-keywords`).

The servers run on workspaces of their own, one with the semantic model switched on in robot.toml and, for the rule
that holds on both analysis paths, one with it off. Each test writes its suite and libraries into a directory of its
own and reads the diagnostics of the suite's namespace.
"""

import itertools
from pathlib import Path
from typing import Iterator, List, Mapping, Optional, Tuple

import pytest

from robotcode.core.lsp.types import Diagnostic
from robotcode.language_server.robotframework.protocol import RobotLanguageServerProtocol
from robotcode.robot.diagnostics.workspace_config import WorkspaceAnalysisConfig
from robotcode.robot.utils import RF_VERSION
from tests.robotcode.language_server.robotframework.tools import language_server, write_project

Workspace = Tuple[RobotLanguageServerProtocol, Path, bool]

_case_counter = itertools.count()

requires_keyword_types = pytest.mark.skipif(
    RF_VERSION < (7, 4), reason="KeywordName and KeywordArgument exist from Robot Framework 7.4 on"
)


def _workspace(tmp_path_factory: pytest.TempPathFactory, semantic_model: bool) -> Iterator[Workspace]:
    root = tmp_path_factory.mktemp("keywords-that-run-keywords")
    with language_server(root, robot_toml_analysis=WorkspaceAnalysisConfig(semantic_model=semantic_model)) as protocol:
        yield protocol, root, semantic_model


@pytest.fixture(scope="module")
def model_path(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Workspace]:
    yield from _workspace(tmp_path_factory, True)


@pytest.fixture(scope="module")
def legacy_path(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Workspace]:
    yield from _workspace(tmp_path_factory, False)


@pytest.fixture(params=["model_path", "legacy_path"])
def both_paths(request: pytest.FixtureRequest) -> Workspace:
    workspace: Workspace = request.getfixturevalue(request.param)
    return workspace


def _diagnostics(
    workspace: Workspace,
    test_body: str,
    libraries: Optional[Mapping[str, str]] = None,
    other_files: Optional[Mapping[str, str]] = None,
) -> List[Diagnostic]:
    protocol, root, semantic_model = workspace
    libraries = libraries or {}
    case = root / f"case_{next(_case_counter)}"
    suite = "*** Settings ***\n" + "".join(f"Library    {name}\n" for name in libraries) + "\n*** Test Cases ***\nT\n"
    write_project(case, {"suite.robot": suite + test_body, **libraries, **(other_files or {})})
    document = protocol.documents.get_or_open_document(case / "suite.robot", "robotframework")
    assert (protocol.documents_cache.get_semantic_model(document) is not None) == semantic_model
    return list(protocol.documents_cache.get_namespace(document).diagnostics)


def _keywords_not_found(diagnostics: List[Diagnostic]) -> List[str]:
    return [d.message for d in diagnostics if d.code == "KeywordNotFound"]


RUN_IT = """\
from robot.api.types import KeywordArgument, KeywordName
from robot.libraries.BuiltIn import BuiltIn


def run_it(name: KeywordName, *args: KeywordArgument):
    BuiltIn().run_keyword(name, *args)
"""

LOG_VALUES = """\
from robot.libraries.BuiltIn import BuiltIn, register_run_keyword


def log_values(*values):
    for value in values:
        BuiltIn().log(value)


register_run_keyword("LogValues", "log_values", 0, deprecation_warning=False)
"""

GREETER = """\
class Greeter:
    def __init__(self, name="World"):
        self.name = name

    def greet(self):
        print(f"Hello {self.name}")
"""


# Keywords that run keywords


def test_keyword_that_runs_a_keyword(model_path: Workspace) -> None:
    diagnostics = _diagnostics(model_path, "    Run Keyword    Unknown Inner\n")

    assert _keywords_not_found(diagnostics) == ["No keyword with name 'Unknown Inner' found."]


@requires_keyword_types
def test_keyword_typed_arguments_of_a_library_keyword(model_path: Workspace) -> None:
    diagnostics = _diagnostics(model_path, "    Run It    Unknown Inner\n", {"RunIt.py": RUN_IT})

    assert _keywords_not_found(diagnostics) == ["No keyword with name 'Unknown Inner' found."]


# Registered keywords run no keyword


def test_library_keyword_registered_as_a_run_keyword(model_path: Workspace) -> None:
    diagnostics = _diagnostics(model_path, "    Log Values    first    second\n", {"LogValues.py": LOG_VALUES})

    assert _keywords_not_found(diagnostics) == []


# BuiltIn keywords that run no keyword


def test_log_many_and_comment(model_path: Workspace) -> None:
    diagnostics = _diagnostics(model_path, "    Log Many    hello    world\n    Comment    some text\n")

    assert _keywords_not_found(diagnostics) == []


def test_variable_name_in_escaped_form(model_path: Workspace) -> None:
    diagnostics = _diagnostics(
        model_path, "    Set Test Variable    \\${y}    2\n    Variable Should Not Exist    \\${z}\n"
    )

    assert _keywords_not_found(diagnostics) == []


def test_dictionary_and_conditional_value(model_path: Workspace) -> None:
    diagnostics = _diagnostics(
        model_path, "    ${d}=    Create Dictionary    a=1\n    ${w}=    Set Variable If    ${TRUE}    a    b\n"
    )

    assert _keywords_not_found(diagnostics) == []


def test_import_at_run_time(model_path: Workspace) -> None:
    diagnostics = _diagnostics(model_path, "    Import Library    Collections\n")

    assert _keywords_not_found(diagnostics) == []


# Arguments that Robot Framework passes unresolved


def test_library_argument_with_the_name_of_a_parameter(both_paths: Workspace) -> None:
    diagnostics = _diagnostics(
        both_paths, "    Import Library    ${CURDIR}/Greeter.py    name=Bob\n", other_files={"Greeter.py": GREETER}
    )

    assert [d.message for d in diagnostics if d.code == "DataError"] == []


def test_value_in_the_form_of_a_named_argument(both_paths: Workspace) -> None:
    diagnostics = _diagnostics(both_paths, "    Set Test Variable    ${x}    name=foo\n")

    assert [d.message for d in diagnostics if d.code == "DataError"] == []


# Keyword name without keyword arguments


@requires_keyword_types
def test_keyword_should_exist_with_an_unknown_keyword(model_path: Workspace) -> None:
    diagnostics = _diagnostics(model_path, "    Keyword Should Exist    Unknown Inner\n")

    assert _keywords_not_found(diagnostics) == ["No keyword with name 'Unknown Inner' found."]


@requires_keyword_types
def test_keyword_should_exist_with_a_message(model_path: Workspace) -> None:
    diagnostics = _diagnostics(model_path, "    Keyword Should Exist    No Operation    custom message\n")

    assert diagnostics == []
