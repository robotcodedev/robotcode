# fish script to run the bundled robotcode
if test -z "$ROBOTCODE_PYTHON"
    echo "RobotCode has no Python environment for this terminal. Select a Python environment for the workspace folder in VS Code and open a new terminal." >&2
    exit 1
end
command $ROBOTCODE_PYTHON $ROBOTCODE_BUNDLED_ROBOTCODE_MAIN $argv
