# PowerShell script to run the bundled RobotCode
# $PSVersionTable.OS and $IsWindows only exist since PowerShell 6, not in Windows PowerShell 5.1
if ($env:OS -eq "Windows_NT") {
    python $env:ROBOTCODE_BUNDLED_ROBOTCODE_MAIN $args
} else {
    python3 $env:ROBOTCODE_BUNDLED_ROBOTCODE_MAIN $args
}
