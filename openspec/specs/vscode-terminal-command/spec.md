# vscode-terminal-command Specification

## Purpose

Defines the `robotcode` command that RobotCode's VS Code extension adds to its terminals, so that RobotCode's CLI works there without being installed, and which Python it runs with.

## Requirements

### Requirement: The command runs with the folder's interpreter

In a terminal of a workspace folder, the bundled `robotcode` SHALL run with the interpreter that RobotCode uses for that folder, the same one as for the language server, discovery and runs. It SHALL do so in `sh`-compatible shells, `fish`, `cmd`, Windows PowerShell 5.1 and PowerShell 7, on every operating system, whichever environment is activated in the terminal.

#### Scenario: Windows PowerShell 5.1

- **WHEN** the user runs `robotcode` in Windows PowerShell 5.1, in a folder whose interpreter is `.venv\Scripts\python.exe`
- **THEN** RobotCode runs with `.venv\Scripts\python.exe`, and Windows doesn't report "Python was not found"

#### Scenario: No environment activated in the terminal

- **WHEN** the folder's interpreter is `.venv/bin/python` and the terminal has no environment activated
- **THEN** `robotcode` runs with `.venv/bin/python`, not with the system Python

#### Scenario: Another environment activated by hand

- **WHEN** the user activates another environment without RobotCode installed in the terminal and runs `robotcode`
- **THEN** RobotCode runs with the folder's interpreter

#### Scenario: Interpreter set in the settings

- **WHEN** `robotcode.python` is set for the folder
- **THEN** `robotcode` in the folder's terminals runs with that interpreter

### Requirement: An installed robotcode comes first

A `robotcode` that is installed in the terminal's active environment SHALL keep running instead of the bundled one.

#### Scenario: RobotCode installed in the activated environment

- **WHEN** RobotCode is installed in the environment that is activated in the terminal and the user runs `robotcode`
- **THEN** the installed `robotcode` runs

### Requirement: Each workspace folder has its own interpreter

In a workspace with several folders, the terminals of each folder SHALL get that folder's interpreter. A terminal that starts outside every workspace folder SHALL get the interpreter of the folder that VS Code assigns it: the only folder, otherwise the folder of the last active editor, otherwise the first folder. In a window without a folder, terminals SHALL get the interpreter that the Python side reports without a folder.

#### Scenario: Two folders with different environments

- **WHEN** folder `a` uses `a/.venv` and folder `b` uses `b/.venv`, and the user opens a terminal in each
- **THEN** `robotcode` runs with `a/.venv` in the terminal of `a` and with `b/.venv` in the terminal of `b`

#### Scenario: Terminal outside every folder

- **WHEN** folder `a` uses `a/.venv` and folder `b` uses `b/.venv`, the user last edited a file of `b`, and opens a terminal that starts outside both folders
- **THEN** `robotcode` runs with `b/.venv`

#### Scenario: Terminal without a folder

- **WHEN** the user opens a terminal in a window without a workspace folder
- **THEN** `robotcode` runs with the interpreter that the Python side reports without a folder

### Requirement: A changed interpreter reaches new terminals

When the interpreter of a folder changes, by a new selection on the Python side, a new virtual environment that RobotCode picks up, or the setting `robotcode.python`, terminals opened afterwards SHALL run `robotcode` with the new interpreter. Open terminals keep the old one until they are restarted.

#### Scenario: Interpreter selected after the terminal was opened

- **WHEN** the user selects another interpreter for the folder and opens a new terminal
- **THEN** `robotcode` in the new terminal runs with the new interpreter

#### Scenario: Terminal that was already open

- **WHEN** the user selects another interpreter for the folder while a terminal of the folder is open
- **THEN** that terminal keeps the old interpreter until it is restarted

### Requirement: Without an interpreter the command says so

When RobotCode knows no interpreter for a terminal, the bundled `robotcode` SHALL start no Python. It SHALL say that RobotCode has no Python environment for the terminal and how to select one, and end with a non-zero exit code.

#### Scenario: No interpreter found

- **WHEN** neither the setting `robotcode.python` nor the Python side gives an interpreter for the folder and the user runs `robotcode` in its terminal
- **THEN** the command prints that RobotCode has no Python environment for this terminal and that one can be selected for the folder in VS Code, and ends with exit code 1
