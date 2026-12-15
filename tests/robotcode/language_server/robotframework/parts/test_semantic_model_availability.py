"""Which documents keep a semantic model, and how a feature gets the model of a document that has none.

The server runs on a workspace of its own, because inlay hints are produced only for documents in a workspace
folder. Each test writes a suite of its own and counts how often that suite is analyzed.
"""

import itertools
import threading
import time
from pathlib import Path
from typing import Any, Iterator, List, Optional, Tuple

import pytest
from pytest_mock import MockerFixture

from robotcode.core.lsp.types import (
    InlayHint,
    Position,
    Range,
    SemanticTokens,
    TextDocumentIdentifier,
    TextDocumentItem,
)
from robotcode.core.text_document import TextDocument
from robotcode.language_server.robotframework.protocol import RobotLanguageServerProtocol
from robotcode.robot.diagnostics.namespace import Namespace, NamespaceBuilder
from robotcode.robot.diagnostics.workspace_config import WorkspaceAnalysisConfig
from tests.robotcode.language_server.robotframework.tools import language_server, write_project

SUITE = """\
*** Test Cases ***
First
    Log    hello    WARN
"""

_suite_counter = itertools.count()


@pytest.fixture(scope="module")
def workspace(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Tuple[RobotLanguageServerProtocol, Path]]:
    root = tmp_path_factory.mktemp("semantic-model-availability")
    with language_server(root, robot_toml_analysis=WorkspaceAnalysisConfig(semantic_model=True)) as protocol:
        yield protocol, root


@pytest.fixture
def suite(workspace: Tuple[RobotLanguageServerProtocol, Path]) -> Iterator[Path]:
    protocol, root = workspace
    name = f"suite_{next(_suite_counter)}.robot"
    path = write_project(root, {name: SUITE}) / name
    yield path
    for document in list(protocol.documents.documents):
        if document.uri.to_path() == path:
            protocol.documents.close_document(document, real_close=True)


def _builds(spy: Any, suite: Path) -> int:
    return sum(1 for call in spy.call_args_list if Path(call.args[0]._source) == suite)


def _open_in_editor(protocol: RobotLanguageServerProtocol, suite: Path) -> TextDocument:
    protocol.documents._text_document_did_open(
        TextDocumentItem(suite.as_uri(), "robotframework", 1, suite.read_text(encoding="utf-8"))
    )
    return protocol.documents.get_or_open_document(suite, "robotframework")


def _inlay_hint_labels(protocol: RobotLanguageServerProtocol, document: TextDocument) -> List[str]:
    hints: Optional[List[InlayHint]] = protocol.robot_inlay_hint.collect(
        protocol.robot_inlay_hint, document, Range(Position(0, 0), Position(len(document.get_lines()), 0))
    )
    return [str(hint.label) for hint in hints or []]


def _semantic_tokens(protocol: RobotLanguageServerProtocol, document: TextDocument) -> List[int]:
    result = protocol.robot_semantic_tokens.collect_full(protocol.robot_semantic_tokens, document)
    assert isinstance(result, SemanticTokens)
    return list(result.data)


def _namespace(protocol: RobotLanguageServerProtocol, document: TextDocument) -> Namespace:
    return protocol.documents_cache.get_namespace(document)


def test_features_after_opening(
    workspace: Tuple[RobotLanguageServerProtocol, Path], suite: Path, mocker: MockerFixture
) -> None:
    protocol, _ = workspace
    builds = mocker.spy(NamespaceBuilder, "build")

    document = _open_in_editor(protocol, suite)
    _namespace(protocol, document)
    tokens = _semantic_tokens(protocol, document)
    labels = _inlay_hint_labels(protocol, document)

    assert _builds(builds, suite) == 1
    assert _namespace(protocol, document).semantic_model is not None
    assert tokens
    assert "message=" in labels
    assert "level=" in labels


def test_document_that_is_not_open(
    workspace: Tuple[RobotLanguageServerProtocol, Path], suite: Path, mocker: MockerFixture
) -> None:
    protocol, _ = workspace
    builds = mocker.spy(NamespaceBuilder, "build")

    document = protocol.documents.get_or_open_document(suite, "robotframework")
    assert _namespace(protocol, document).semantic_model is None
    labels = _inlay_hint_labels(protocol, document)

    assert _builds(builds, suite) == 2
    assert _namespace(protocol, document).semantic_model is None
    assert labels == _inlay_hint_labels(protocol, _open_in_editor(protocol, suite))
    assert "message=" in labels
    assert "level=" in labels


# TODO: flaky in the v2.9.0 tag build (windows-latest, Python 3.10, RF 6.0): the server's own diagnostics thread
#  (DiagnosticsProtocolPart._analyse_document) built the edited suite before the "diagnostics-loop" thread, so builds
#  had two entries; make the test independent of the server's diagnostics or find out why the suite was built twice.
def test_request_during_the_analysis_after_an_edit(
    workspace: Tuple[RobotLanguageServerProtocol, Path], suite: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    protocol, _ = workspace
    document = _open_in_editor(protocol, suite)
    _namespace(protocol, document)
    document.apply_full_change(2, SUITE.replace("hello", "changed"))

    builds: List[str] = []
    started = threading.Event()
    build = NamespaceBuilder.build

    def slow_build(self: NamespaceBuilder) -> Namespace:
        if Path(self._source) == suite:
            builds.append(threading.current_thread().name)
            started.set()
            time.sleep(0.3)
        return build(self)

    monkeypatch.setattr(NamespaceBuilder, "build", slow_build)
    # the diagnostics loop renews the analysis after the edit
    analysis = threading.Thread(target=lambda: _namespace(protocol, document), name="diagnostics-loop")
    analysis.start()
    assert started.wait(30)
    tokens = _semantic_tokens(protocol, document)
    analysis.join()

    assert builds == ["diagnostics-loop"]
    assert tokens


def test_second_request(
    workspace: Tuple[RobotLanguageServerProtocol, Path], suite: Path, mocker: MockerFixture
) -> None:
    protocol, _ = workspace
    builds = mocker.spy(NamespaceBuilder, "build")

    document = protocol.documents.get_or_open_document(suite, "robotframework")
    _namespace(protocol, document)
    first = _inlay_hint_labels(protocol, document)
    second = _inlay_hint_labels(protocol, document)

    # the namespace of the document, then the one with the model
    assert _builds(builds, suite) == 2
    assert second == first
    assert _namespace(protocol, document).semantic_model is None


def test_feature_after_closing(
    workspace: Tuple[RobotLanguageServerProtocol, Path], suite: Path, mocker: MockerFixture
) -> None:
    protocol, _ = workspace
    # known before it is opened, as the workspace analysis knows the files: closing then keeps its namespace
    protocol.documents.get_or_open_document(suite, "robotframework")
    document = _open_in_editor(protocol, suite)
    assert _namespace(protocol, document).semantic_model is not None
    protocol.documents._text_document_did_close(TextDocumentIdentifier(suite.as_uri()))

    builds = mocker.spy(NamespaceBuilder, "build")
    labels = _inlay_hint_labels(protocol, document)

    assert _builds(builds, suite) == 1
    assert "message=" in labels


def test_file_opened_after_a_restart(
    workspace: Tuple[RobotLanguageServerProtocol, Path], suite: Path, mocker: MockerFixture
) -> None:
    protocol, _ = workspace
    # a fresh analysis of the file that is not open; its namespace goes into the cache
    document = protocol.documents.get_or_open_document(suite, "robotframework")
    fresh = _semantic_tokens(protocol, document)
    protocol.documents.close_document(document, real_close=True)

    from_data = mocker.spy(Namespace, "from_data")
    document = protocol.documents.get_or_open_document(suite, "robotframework")
    _namespace(protocol, document)
    assert any(Path(call.args[0].source) == suite for call in from_data.call_args_list)

    builds = mocker.spy(NamespaceBuilder, "build")
    document = _open_in_editor(protocol, suite)
    restored = _semantic_tokens(protocol, document)

    assert _builds(builds, suite) == 1
    assert restored == fresh
