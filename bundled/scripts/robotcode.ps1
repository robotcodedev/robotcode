# PowerShell script to run the bundled RobotCode
if (-not $env:ROBOTCODE_PYTHON) {
    [Console]::Error.WriteLine("RobotCode has no Python environment for this terminal. Select a Python environment for the workspace folder in VS Code and open a new terminal.")
    exit 1
}
& $env:ROBOTCODE_PYTHON $env:ROBOTCODE_BUNDLED_ROBOTCODE_MAIN $args
