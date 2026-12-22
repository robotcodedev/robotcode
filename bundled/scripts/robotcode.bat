@echo off
:: Bat script to run the bundled RobotCode
if "%ROBOTCODE_PYTHON%"=="" (
    echo RobotCode has no Python environment for this terminal. Select a Python environment for the workspace folder in VS Code and open a new terminal. 1>&2
    exit /b 1
)
"%ROBOTCODE_PYTHON%" "%ROBOTCODE_BUNDLED_ROBOTCODE_MAIN%" %*
