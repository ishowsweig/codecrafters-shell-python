import sys
import os
import subprocess
import readline

# Built-in shell commands
BUILTIN_COMMANDS = ['exit', 'echo', 'type', 'pwd', 'cd', 'complete', 'jobs']
# Registered completer script commands
COMPLETIONS = {}    # command -> completer_path
# Background jobs
JOBS = []   # [job_number, pid, command_string]


def get_path_executables():
    """Return a set of all executable names found in PATH directories."""
    executables = set()
    path = os.environ.get('PATH', '')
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
        return ''
    prefix = strings[0]
    for s in strings[1:]:
        while not s.startswith(prefix):
            prefix = prefix[:-1]
            if not prefix:
                return ''
    return prefix


_tab_pressed_once = False


def completer(text, state):
    global _tab_pressed_once

    full_line = readline.get_line_buffer()

    # ------------------------------------------------------------------ #
    # Filename / path completion (when typing an argument after a space)  #
    # ------------------------------------------------------------------ #
    if ' ' in full_line:
        cmd = full_line.split()[0]
        if cmd in COMPLETIONS:
            if state == 0:
                try:
                    # argv[2]: current word being completed (text)
                    # argv[3]: previous word (word before cursor), or empty string
                    parts = full_line.split()
                    prev_word = parts[-2] if len(parts) >= 2 and not full_line.endswith(' ') else (
                        parts[-1] if parts else '')
                    # If text is empty (cursor after a space), prev is last complete word
                    if full_line.endswith(' '):
                        prev_word = parts[-1] if parts else ''

                    result = subprocess.run(
                        [COMPLETIONS[cmd], cmd, text, prev_word],
                        capture_output=True, text=True,
                        env={**os.environ, 'COMP_LINE': full_line, 'COMP_POINT': str(len(full_line))}
                    )
                    lines = sorted(line for line in result.stdout.splitlines() if line.strip())

                    if len(lines) == 0:
                        pass
                    if len(lines) == 1:
                        _tab_pressed_once = False
                        return lines[0] + ' '
                    else:
                        # Multiple candidates: check for LCP first
                        lcp = longest_common_prefix(lines)
                        if lcp > text:
                            _tab_pressed_once = False
                            return lcp + ' ' if len([l for l in lines if l == lcp]) == 1 else lcp
                        # LCP == current input: bell first, list on second tab
                        if not _tab_pressed_once:
                            _tab_pressed_once = True
                            sys.stdout.write('\x07')
                            sys.stdout.flush()
                        else:
                            _tab_pressed_once = False
                            sys.stdout.write('\n' + '  '.join(lines) + '\n')
                            sys.stdout.write('$ ' + full_line)
                            sys.stdout.flush()
                except Exception:
                    pass
            return None

        if '/' in text:
            dir_part, prefix = text.rsplit('/', 1)
            search_dir = dir_part + '/'
        else:
            dir_part = '.'
            prefix = text
            search_dir = ''

        try:
            entries = os.listdir(dir_part)
        except OSError:
            _tab_pressed_once = False
            sys.stdout.write('\x07')
            sys.stdout.flush()
            return None

        matches = sorted(e for e in entries if e.startswith(prefix))

        if not matches:
            _tab_pressed_once = False
            sys.stdout.write('\x07')
            sys.stdout.flush()
            return None

        if len(matches) == 1:
            _tab_pressed_once = False
            if state == 0:
                match = matches[0]
                full_match_path = os.path.join(dir_part, match)
                suffix = '/' if os.path.isdir(full_match_path) else ' '
                return search_dir + match + suffix
            return None

        # Multiple matches — try LCP first
        lcp = longest_common_prefix(matches)

        if lcp > prefix:
            # Can extend to LCP (no trailing char — multiple matches remain)
            _tab_pressed_once = False
            if state == 0:
                return search_dir + lcp
            return None

        # LCP == current prefix: bell on first tab, list on second
        display = [
            e + '/' if os.path.isdir(os.path.join(dir_part, e)) else e
            for e in matches
        ]

        if not _tab_pressed_once:
            _tab_pressed_once = True
            sys.stdout.write('\x07')
            sys.stdout.flush()
            return None
        else:
            _tab_pressed_once = False
            if state == 0:
                sys.stdout.write('\n' + '  '.join(display) + '\n')
                sys.stdout.write('$ ' + full_line)
                sys.stdout.flush()
            return None

    # ------------------------------------------------------------------ #
    # Command name completion                                              #
    # ------------------------------------------------------------------ #
    candidates = list(BUILTIN_COMMANDS) + list(get_path_executables())
    matches = sorted(set(cmd for cmd in candidates if cmd.startswith(text)))

    if not matches:
        _tab_pressed_once = False
        return None

    if len(matches) == 1:
        _tab_pressed_once = False
        if state == 0:
            return matches[0] + ' '
        return None

    lcp = longest_common_prefix(matches)

    if lcp > text:
        _tab_pressed_once = False
        if state == 0:
            return lcp
        return None
    else:
        if not _tab_pressed_once:
            _tab_pressed_once = True
            sys.stdout.write('\x07')
            sys.stdout.flush()
            return None
        else:
            _tab_pressed_once = False
            if state == 0:
                sys.stdout.write('\n' + '  '.join(matches) + '\n')
                sys.stdout.write('$ ' + full_line)
                sys.stdout.flush()
            return None


readline.set_completer(completer)
readline.parse_and_bind('tab: complete')
readline.parse_and_bind('set completion-query-items -1')
readline.parse_and_bind('set show-all-if-unmodified off')
readline.set_completion_display_matches_hook(lambda *_: None)
readline.set_completer_delims(' ')


def parse_args(input_str):
    """Parse a command string into arguments, handling single/double quotes and backslash escaping."""
    args = []
    current = ''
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
            elif char == '\\' and i + 1 < len(input_str):
                next_char = input_str[i + 1]
                if next_char in ('"', '\\', '$', '`', '\n'):
                    current += next_char
                    i += 1
                else:
                    current += char
            else:
                current += char

        else:  # Unquoted
            if char == '\\' and i + 1 < len(input_str):
                current += input_str[i + 1]
                i += 1
            elif char == "'":
                in_single_quote = True
            elif char == '"':
                in_double_quote = True
            elif char == ' ':
                if current:
                    args.append(current)
                    current = ''
            else:
                current += char

        i += 1

    if current:
        args.append(current)

    return args


def extract_redirection(args):
    """
    Scan args for >, 1>, 2>, >>, 1>>, 2>> redirection tokens.
    Returns (filtered_args, stdout_file, stdout_append, stderr_file, stderr_append).
    """
    filtered = []
    stdout_file = None
    stdout_append = False
    stderr_file = None
    stderr_append = False
    i = 0
    while i < len(args):
        if args[i] in ('>>', '1>>'):
            if i + 1 < len(args):
                stdout_file = args[i + 1]
                stdout_append = True
                i += 2
            else:
                i += 1
        elif args[i] in ('>', '1>'):
            if i + 1 < len(args):
                stdout_file = args[i + 1]
                stdout_append = False
                i += 2
            else:
                i += 1
        elif args[i] == '2>>':
            if i + 1 < len(args):
                stderr_file = args[i + 1]
                stderr_append = True
                i += 2
            else:
                i += 1
        elif args[i] == '2>':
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
    """Search PATH directories for an executable matching the command name."""
    path = os.environ.get('PATH', '')
    dirs = path.split(os.pathsep)
    for directory in dirs:
        if not os.path.isdir(directory):
            continue
        for file in os.listdir(directory):
            filename, ext = os.path.splitext(file)
            if filename.lower() == command:
                full_path = os.path.join(directory, file)
                if os.access(full_path, os.X_OK):
                    return full_path
    return -1


def main():
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()
        user_input = input()

        args = parse_args(user_input)
        if not args:
            continue

        args, stdout_file, stdout_append, stderr_file, stderr_append = extract_redirection(args)

        # Check for background execution
        background = False
        if args and args[-1] == '&':
            background = True
            args = args[:-1]
        if not args:
            continue

        command = args[0]
        rest = args[1:]

        stdout_mode = 'a' if stdout_append else 'w'
        stderr_mode = 'a' if stderr_append else 'w'
        stdout_out = open(stdout_file, stdout_mode) if stdout_file else None
        stderr_out = open(stderr_file, stderr_mode) if stderr_file else None

        try:
            if command == 'exit':
                sys.exit(0)

            elif command == 'echo':
                print(' '.join(rest), file=stdout_out or sys.stdout)

            elif command == 'type':
                arg = rest[0] if rest else ''
                out = stdout_out or sys.stdout
                if arg in BUILTIN_COMMANDS:
                    print(f"{arg} is a shell builtin", file=out)
                elif check_path_variable(arg) != -1:
                    print(f'{arg} is {check_path_variable(arg)}', file=out)
                else:
                    print(f"{arg}: not found", file=out)

            elif command == 'pwd':
                print(os.getcwd(), file=stdout_out or sys.stdout)

            elif command == 'cd':
                path = rest[0] if rest else ''
                if path == '~' or path.startswith('~/'):
                    home = os.environ.get('HOME', '')
                    path = home + path[1:]
                if os.path.isdir(path):
                    os.chdir(path)
                else:
                    print(f"cd: {path}: No such file or directory", file=stderr_out or sys.stderr)

            elif command == 'complete':
                # '-C' tells complete to register a completer script for a command
                if rest and rest[0] == '-C':
                    completer_path = rest[1] if len(rest) > 1 else ''
                    cmd_name = rest[2] if len(rest) > 2 else ''
                    COMPLETIONS[cmd_name] = completer_path
                # -r tells complete to remove registered completion rules for specified command
                elif rest and rest[0] == '-r':
                    cmd_name = rest[1] if len(rest) > 1 else ''
                    COMPLETIONS.pop(cmd_name, None) # no-op if not registered
                # '-p' tells complete to print the completion specification registered for a given command
                elif rest and rest[0] == '-p':
                    cmd_name = rest[1] if len(rest) > 1 else ''
                    if cmd_name in COMPLETIONS:
                        path = COMPLETIONS[cmd_name]
                        print(f"complete -C '{path}' {cmd_name}", file=stdout_out or sys.stdout)
                    else:
                        print(f"complete: {cmd_name}: no completion specification", file=stderr_out or sys.stderr)

            elif command == 'jobs':
                done = []
                still_running = []
                for job in JOBS:
                    if job['proc'].poll() is not None:
                        done.append(job)
                    else:
                        still_running.append(job)

                # Combine for display: running jobs stay, done jobs shown then removed
                display = still_running + done
                all_jobs = sorted(done + still_running, key=lambda j: j['num'])
                for job in all_jobs:
                    is_done = job['proc'].poll() is not None
                    if len(all_jobs) == 1:
                        marker = '+'
                    elif job == all_jobs[-1]:
                        marker = '+'
                    elif job == all_jobs[-2]:
                        marker = '-'
                    else:
                        marker = ' '
                    if is_done:
                        cmd = job['cmd'].removesuffix(' &')
                        print(f"[{job['num']}]{marker}  {'Done':<23} {cmd}")
                    else:
                        print(f"[{job['num']}]{marker}  {'Running':<23} {job['cmd']}")
                # Remove done jobs from JOBS
                for job in done:
                    JOBS.remove(job)

            else:
                full_path = check_path_variable(command)
                if full_path != -1:
                    if background:
                        proc = subprocess.Popen(
                            [command, *rest],
                            executable=full_path,
                            stdout=stdout_out,
                            stderr=stderr_out
                        )
                        job_num = len(JOBS) + 1
                        JOBS.append({'num': job_num, 'pid': proc.pid, 'cmd': ' '.join(args) + ' &', 'proc': proc})
                        print(f"[{job_num}] {proc.pid}")
                    else:
                        subprocess.run(
                            [command, *rest],
                            executable=full_path,
                            stdout=stdout_out,
                            stderr=stderr_out
                        )
                else:
                    print(f"{command}: command not found", file=stderr_out or sys.stderr)

        finally:
            if stdout_out:
                stdout_out.close()
            if stderr_out:
                stderr_out.close()


if __name__ == "__main__":
    main()