import os
import subprocess
import sys

import readline

BUILTIN_COMMANDS = ["exit", "echo", "type", "pwd", "cd", "complete", "jobs"]
COMPLETIONS = {}  # command -> completer_path
JOBS = []  # list of job dicts
NEXT_JOB_NUM = 1


def get_path_executables():
    executables = set()
    path = os.environ.get("PATH", "")
    for directory in path.split(os.pathsep):
        if not os.path.isdir(directory):
            continue
        for file in os.listdir(directory):
            full_path = os.path.join(directory, file)
            if os.access(full_path, os.X_OK):
                executables.add(file)
    return executables


def longest_common_prefix(strings):
    if not strings:
        return ""
    prefix = strings[0]
    for s in strings[1:]:
        while not s.startswith(prefix):
            prefix = prefix[:-1]
            if not prefix:
                return ""
    return prefix


_tab_pressed_once = False


def completer(text, state):
    global _tab_pressed_once

    full_line = readline.get_line_buffer()

    # Filename / path completion when typing an argument after a space.
    if " " in full_line:
        cmd = full_line.split()[0]

        # Registered completer script takes priority.
        if cmd in COMPLETIONS:
            if state == 0:
                try:
                    parts = full_line.split()
                    prev_word = (
                        parts[-1]
                        if full_line.endswith(" ")
                        else (parts[-2] if len(parts) >= 2 else "")
                    )

                    result = subprocess.run(
                        [COMPLETIONS[cmd], cmd, text, prev_word],
                        capture_output=True,
                        text=True,
                        env={
                            **os.environ,
                            "COMP_LINE": full_line,
                            "COMP_POINT": str(len(full_line)),
                        },
                    )
                    lines = sorted(
                        line for line in result.stdout.splitlines() if line.strip()
                    )

                    if len(lines) == 0:
                        pass
                    elif len(lines) == 1:
                        _tab_pressed_once = False
                        return lines[0] + " "
                    else:
                        lcp = longest_common_prefix(lines)
                        if lcp > text:
                            _tab_pressed_once = False
                            return (
                                lcp + " "
                                if len([line for line in lines if line == lcp]) == 1
                                else lcp
                            )
                        if not _tab_pressed_once:
                            _tab_pressed_once = True
                            sys.stdout.write("\x07")
                            sys.stdout.flush()
                        else:
                            _tab_pressed_once = False
                            sys.stdout.write("\n" + "  ".join(lines) + "\n")
                            sys.stdout.write("$ " + full_line)
                            sys.stdout.flush()
                except Exception:
                    pass
            return None

        # Filename completion.
        if "/" in text:
            dir_part, prefix = text.rsplit("/", 1)
            search_dir = dir_part + "/"
        else:
            dir_part = "."
            prefix = text
            search_dir = ""

        try:
            entries = os.listdir(dir_part)
        except OSError:
            _tab_pressed_once = False
            sys.stdout.write("\x07")
            sys.stdout.flush()
            return None

        matches = sorted(e for e in entries if e.startswith(prefix))

        if not matches:
            _tab_pressed_once = False
            sys.stdout.write("\x07")
            sys.stdout.flush()
            return None

        if len(matches) == 1:
            _tab_pressed_once = False
            if state == 0:
                match = matches[0]
                full_match_path = os.path.join(dir_part, match)
                suffix = "/" if os.path.isdir(full_match_path) else " "
                return search_dir + match + suffix
            return None

        lcp = longest_common_prefix(matches)

        if lcp > prefix:
            _tab_pressed_once = False
            if state == 0:
                return search_dir + lcp
            return None

        display = [
            e + "/" if os.path.isdir(os.path.join(dir_part, e)) else e
            for e in matches
        ]

        if not _tab_pressed_once:
            _tab_pressed_once = True
            sys.stdout.write("\x07")
            sys.stdout.flush()
            return None

        _tab_pressed_once = False
        if state == 0:
            sys.stdout.write("\n" + "  ".join(display) + "\n")
            sys.stdout.write("$ " + full_line)
            sys.stdout.flush()
        return None

    # Command name completion.
    candidates = list(BUILTIN_COMMANDS) + list(get_path_executables())
    matches = sorted(set(cmd for cmd in candidates if cmd.startswith(text)))

    if not matches:
        _tab_pressed_once = False
        return None

    if len(matches) == 1:
        _tab_pressed_once = False
        if state == 0:
            return matches[0] + " "
        return None

    lcp = longest_common_prefix(matches)

    if lcp > text:
        _tab_pressed_once = False
        if state == 0:
            return lcp
        return None

    if not _tab_pressed_once:
        _tab_pressed_once = True
        sys.stdout.write("\x07")
        sys.stdout.flush()
        return None
    else:
        _tab_pressed_once = False
        if state == 0:
            sys.stdout.write("\n" + "  ".join(matches) + "\n")
            sys.stdout.write("$ " + full_line)
            sys.stdout.flush()
        return None


readline.set_completer(completer)
readline.parse_and_bind("tab: complete")
readline.parse_and_bind("set completion-query-items -1")
readline.parse_and_bind("set show-all-if-unmodified off")
if hasattr(readline, "set_completion_display_matches_hook"):
    readline.set_completion_display_matches_hook(lambda *_: None)
readline.set_completer_delims(" ")


def parse_args(input_str):
    args = []
    current = ""
    in_single_quote = False
    in_double_quote = False
    i = 0

    while i < len(input_str):
        char = input_str[i]

        if in_single_quote:
            if char == "'":
                in_single_quote = False
            else:
                current += char

        elif in_double_quote:
            if char == '"':
                in_double_quote = False
            elif char == "\\" and i + 1 < len(input_str):
                next_char = input_str[i + 1]
                if next_char in ('"', "\\", "$", "`", "\n"):
                    current += next_char
                    i += 1
                else:
                    current += char
            else:
                current += char

        else:
            if char == "\\" and i + 1 < len(input_str):
                current += input_str[i + 1]
                i += 1
            elif char == "'":
                in_single_quote = True
            elif char == '"':
                in_double_quote = True
            elif char == " ":
                if current:
                    args.append(current)
                    current = ""
            else:
                current += char

        i += 1

    if current:
        args.append(current)

    return args


def extract_redirection(args):
    filtered = []
    stdout_file = None
    stdout_append = False
    stderr_file = None
    stderr_append = False
    i = 0
    while i < len(args):
        if args[i] in (">>", "1>>"):
            if i + 1 < len(args):
                stdout_file = args[i + 1]
                stdout_append = True
                i += 2
            else:
                i += 1
        elif args[i] in (">", "1>"):
            if i + 1 < len(args):
                stdout_file = args[i + 1]
                stdout_append = False
                i += 2
            else:
                i += 1
        elif args[i] == "2>>":
            if i + 1 < len(args):
                stderr_file = args[i + 1]
                stderr_append = True
                i += 2
            else:
                i += 1
        elif args[i] == "2>":
            if i + 1 < len(args):
                stderr_file = args[i + 1]
                stderr_append = False
                i += 2
            else:
                i += 1
        else:
            filtered.append(args[i])
            i += 1
    return filtered, stdout_file, stdout_append, stderr_file, stderr_append


def check_path_variable(command):
    path = os.environ.get("PATH", "")
    dirs = path.split(os.pathsep)
    for directory in dirs:
        if not os.path.isdir(directory):
            continue
        for file in os.listdir(directory):
            filename, _ext = os.path.splitext(file)
            if filename.lower() == command:
                full_path = os.path.join(directory, file)
                if os.access(full_path, os.X_OK):
                    return full_path
    return -1


def job_marker(index, total):
    if index == total - 1:
        return "+"
    if index == total - 2:
        return "-"
    return " "


def reap_jobs(notify=True):
    """Check for completed jobs, optionally print Done lines, remove from JOBS."""
    for job in JOBS:
        job["done"] = job["proc"].poll() is not None

    done_jobs = sorted([j for j in JOBS if j["done"]], key=lambda j: j["num"])
    all_jobs = sorted(JOBS, key=lambda j: j["num"])

    if notify:
        for job in done_jobs:
            marker = job_marker(all_jobs.index(job), len(all_jobs))
            cmd = job["cmd"].removesuffix(" &")
            print(f"[{job['num']}]{marker}  {'Done':<23} {cmd}")

    JOBS[:] = [j for j in JOBS if not j["done"]]


def main():
    global NEXT_JOB_NUM

    while True:
        reap_jobs()
        sys.stdout.write("$ ")
        sys.stdout.flush()

        try:
            user_input = input()
        except EOFError:
            break

        args = parse_args(user_input)
        if not args:
            continue

        args, stdout_file, stdout_append, stderr_file, stderr_append = (
            extract_redirection(args)
        )
        if not args:
            continue

        background = False
        if args and args[-1] == "&":
            background = True
            args = args[:-1]
        if not args:
            continue

        command = args[0]
        rest = args[1:]

        stdout_mode = "a" if stdout_append else "w"
        stderr_mode = "a" if stderr_append else "w"
        stdout_out = open(stdout_file, stdout_mode) if stdout_file else None
        stderr_out = open(stderr_file, stderr_mode) if stderr_file else None

        try:
            if command == "exit":
                sys.exit(0)

            elif command == "echo":
                print(" ".join(rest), file=stdout_out or sys.stdout)

            elif command == "type":
                arg = rest[0] if rest else ""
                out = stdout_out or sys.stdout
                if arg in BUILTIN_COMMANDS:
                    print(f"{arg} is a shell builtin", file=out)
                elif check_path_variable(arg) != -1:
                    print(f"{arg} is {check_path_variable(arg)}", file=out)
                else:
                    print(f"{arg}: not found", file=out)

            elif command == "pwd":
                print(os.getcwd(), file=stdout_out or sys.stdout)

            elif command == "cd":
                path = rest[0] if rest else ""
                if path == "~" or path.startswith("~/"):
                    home = os.environ.get("HOME", "")
                    path = home + path[1:]
                if os.path.isdir(path):
                    os.chdir(path)
                else:
                    print(
                        f"cd: {path}: No such file or directory",
                        file=stderr_out or sys.stderr,
                    )

            elif command == "complete":
                if rest and rest[0] == "-C":
                    completer_path = rest[1] if len(rest) > 1 else ""
                    cmd_name = rest[2] if len(rest) > 2 else ""
                    COMPLETIONS[cmd_name] = completer_path
                elif rest and rest[0] == "-r":
                    cmd_name = rest[1] if len(rest) > 1 else ""
                    COMPLETIONS.pop(cmd_name, None)
                elif rest and rest[0] == "-p":
                    cmd_name = rest[1] if len(rest) > 1 else ""
                    if cmd_name in COMPLETIONS:
                        path = COMPLETIONS[cmd_name]
                        print(
                            f"complete -C '{path}' {cmd_name}",
                            file=stdout_out or sys.stdout,
                        )
                    else:
                        print(
                            f"complete: {cmd_name}: no completion specification",
                            file=stderr_out or sys.stderr,
                        )

            elif command == "jobs":
                reap_jobs(notify=False)
                all_jobs = sorted(JOBS, key=lambda j: j["num"])
                for i, job in enumerate(all_jobs):
                    marker = job_marker(i, len(all_jobs))
                    print(f"[{job['num']}]{marker}  {'Running':<23} {job['cmd']}")

            else:
                full_path = check_path_variable(command)
                if full_path != -1:
                    if background:
                        proc = subprocess.Popen(
                            [command, *rest],
                            executable=full_path,
                            stdout=stdout_out,
                            stderr=stderr_out,
                        )
                        job_num = NEXT_JOB_NUM
                        NEXT_JOB_NUM += 1
                        JOBS.append(
                            {
                                "num": job_num,
                                "pid": proc.pid,
                                "cmd": " ".join(args) + " &",
                                "proc": proc,
                                "done": False,
                            }
                        )
                        print(f"[{job_num}] {proc.pid}")
                    else:
                        subprocess.run(
                            [command, *rest],
                            executable=full_path,
                            stdout=stdout_out,
                            stderr=stderr_out,
                        )
                else:
                    print(f"{command}: command not found", file=stderr_out or sys.stderr)

        finally:
            if stdout_out:
                stdout_out.close()
            if stderr_out:
                stderr_out.close()
