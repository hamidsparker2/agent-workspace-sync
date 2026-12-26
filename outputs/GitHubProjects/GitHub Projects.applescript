on run
    set pythonPath to quoted form of (POSIX path of (path to home folder) & ".github-projects/venv/bin/python")
    set projectPath to quoted form of (POSIX path of (path to home folder) & ".github-projects/app/projects.py")
    set command to "export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH; " & pythonPath & " " & projectPath & " >/tmp/github-projects-app.log 2>&1"
    do shell script command
end run
