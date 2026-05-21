import sys
import os
import subprocess
import readline
import re

BUILTIN_COMMANDS = ['exit', 'echo', 'type', 'pwd', 'cd', 'complete', 'jobs', 'history', 'declare']
COMPLETIONS = {}
JOBS = []
HISTORY = []
HISTORY_LAST_APPENDED = 0
VARIABLES = {}

def get_path_executables():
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

    if ' ' in full_line:
        cmd = full_line.split()[0]

        if cmd in COMPLETIONS:
            if state == 0:
                try:
                    parts = full_line.split()
                    prev_word = parts[-1] if full_line.endswith(' ') else (parts[-2] if len(parts) >= 2 else '')

                    result = subprocess.run(
                        [COMPLETIONS[cmd], cmd, text, prev_word],
                        capture_output=True, text=True,
                        env={**os.environ, 'COMP_LINE': full_line, 'COMP_POINT': str(len(full_line))}
                    )
                    lines = sorted(line for line in result.stdout.splitlines() if line.strip())

                    if len(lines) == 0:
                        pass
                    elif len(lines) == 1:
                        _tab_pressed_once = False
                        return lines[0] + ' '
                    else:
                        lcp = longest_common_prefix(lines)
                        if lcp > text:
                            _tab_pressed_once = False
                            return lcp + ' ' if len([l for l in lines if l == lcp]) == 1 else lcp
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

        lcp = longest_common_prefix(matches)

        if lcp > prefix:
            _tab_pressed_once = False
            if state == 0:
                return search_dir + lcp
            return None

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
readline.set_auto_history(True)

def parse_args(input_str):
    args = []
    current = ''
    in_single = False
    in_double = False
    i = 0

    while i < len(input_str):
        c = input_str[i]

        if in_single:
            if c == "'":
                in_single = False
            else:
                current += c

        elif in_double:
            if c == '"':
                in_double = False
            elif c == '\\' and i + 1 < len(input_str):
                nxt = input_str[i+1]
                if nxt in ('"', '\\', '$', '`', '\n'):
                    current += nxt
                    i += 1
                else:
                    current += c
            else:
                current += c

        else:
            if c == '\\' and i + 1 < len(input_str):
                current += input_str[i+1]
                i += 1
            elif c == "'":
                in_single = True
            elif c == '"':
                in_double = True
            elif c == ' ':
                if current:
                    args.append(current)
                    current = ''
            else:
                current += c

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
        tok = args[i]

        if tok in ('>>', '1>>'):
            stdout_file = args[i+1]
            stdout_append = True
            i += 2
        elif tok in ('>', '1>'):
            stdout_file = args[i+1]
            stdout_append = False
            i += 2
        elif tok == '2>>':
            stderr_file = args[i+1]
            stderr_append = True
            i += 2
        elif tok == '2>':
            stderr_file = args[i+1]
            stderr_append = False
            i += 2
        else:
            filtered.append(tok)
            i += 1

    return filtered, stdout_file, stdout_append, stderr_file, stderr_append

def check_path_variable(command):
    path = os.environ.get('PATH', '')
    for directory in path.split(os.pathsep):
        if not os.path.isdir(directory):
            continue
        for file in os.listdir(directory):
            filename, ext = os.path.splitext(file)
            if filename.lower() == command:
                full = os.path.join(directory, file)
                if os.access(full, os.X_OK):
                    return full
    return -1

def next_job_number():
    used = {job['num'] for job in JOBS}
    n = 1
    while n in used:
        n += 1
    return n

def reap_jobs():
    for job in JOBS:
        if job['proc'].poll() is not None:
            job['done'] = True

def print_done_jobs():
    for job in JOBS:
        if job.get('done') and not job.get('reported'):
            cmd = job['cmd'].removesuffix(' &')
            print(f"[{job['num']}]+  Done                 {cmd}")
            job['reported'] = True

def run_pipeline(left, right, stdout_out, stderr_out):
    r, w = os.pipe()

    pid1 = os.fork()
    if pid1 == 0:
        os.dup2(w, 1)
        os.close(r)
        os.close(w)
        full = check_path_variable(left[0])
        os.execv(full, left)

    pid2 = os.fork()
    if pid2 == 0:
        os.dup2(r, 0)
        os.close(w)
        os.close(r)
        full = check_path_variable(right[0])
        os.execv(full, right)

    os.close(r)
    os.close(w)
    os.waitpid(pid1, 0)
    os.waitpid(pid2, 0)

def read_history_from_file(hist_file):
    try:
        with open(hist_file, 'r', encoding='utf-8') as file:
            return [line for line in file.read().splitlines() if line.strip()]
    except Exception:
        return []

def write_history_to_file(hist_file, hist):
    try:
        with open(hist_file, 'w', encoding='utf-8') as file:
            history_output = '\n'.join(hist)
            history_output += '\n'
            file.write(history_output)
    except Exception:
        return []

def save_history_on_exit():
    global HISTORY_LAST_APPENDED
    hist_file = os.environ.get('HISTFILE', '')
    if hist_file:
        new_entries = HISTORY[HISTORY_LAST_APPENDED:]
        if new_entries:
            try:
                with open(hist_file, 'a', encoding='utf-8') as f:
                    f.write('\n'.join(new_entries) + '\n')
            except Exception:
                pass

def expand_variables(args):
    expanded = []
    for arg in args:
        result = re.sub(
            r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)',
            lambda m: VARIABLES.get(m.group(1) or m.group(2), os.environ.get(m.group(1) or m.group(2), '')),
            arg
        )
        if result != '':
            expanded.append(result)
    return expanded

def main():
    global HISTORY_LAST_APPENDED
    hist_file = os.environ.get('HISTFILE', '')
    if hist_file and os.path.isfile(hist_file) and os.access(hist_file, os.R_OK):
        loaded = read_history_from_file(hist_file)
        if loaded:
            HISTORY.extend(loaded)
            HISTORY_LAST_APPENDED = len(HISTORY)
    while True:
        reap_jobs()
        print_done_jobs()


        try:
            user_input = input("$ ")
        except EOFError:
            save_history_on_exit()
            break

        args = parse_args(user_input)
        if not args:
            continue
        args = expand_variables(args)

        # Pipeline detection BEFORE redirection
        if '|' in args:
            pipe_index = args.index('|')
            left = args[:pipe_index]
            right = args[pipe_index+1:]
            left = expand_variables(left)
            right = expand_variables(right)

            if not left or not right:
                continue

            left, stdout_file, stdout_append, stderr_file, stderr_append = extract_redirection(left)
            right, _, _, _, _ = extract_redirection(right)

            stdout_mode = 'a' if stdout_append else 'w'
            stderr_mode = 'a' if stderr_append else 'w'
            stdout_out = open(stdout_file, stdout_mode) if stdout_file else None
            stderr_out = open(stderr_file, stderr_mode) if stderr_file else None

            try:
                run_pipeline(left, right, stdout_out, stderr_out)
            finally:
                if stdout_out: stdout_out.close()
                if stderr_out: stderr_out.close()

            reap_jobs()
            print_done_jobs()
            continue

        args, stdout_file, stdout_append, stderr_file, stderr_append = extract_redirection(args)
        if not args:
            continue

        background = False
        if args and args[-1] == '&':
            background = True
            args = args[:-1]
        if not args:
            continue

        command = args[0]
        rest = args[1:]
        HISTORY.append(user_input)

        stdout_mode = 'a' if stdout_append else 'w'
        stderr_mode = 'a' if stderr_append else 'w'
        stdout_out = open(stdout_file, stdout_mode) if stdout_file else None
        stderr_out = open(stderr_file, stderr_mode) if stderr_file else None

        try:
            if command == 'exit':
                save_history_on_exit()
                sys.exit(0)

            elif command == 'echo':
                print(' '.join(rest), file=stdout_out or sys.stdout)

            elif command == 'type':
                arg = rest[0] if rest else ''
                out = stdout_out or sys.stdout
                if arg in BUILTIN_COMMANDS:
                    print(f"{arg} is a shell builtin", file=out)
                else:
                    full = check_path_variable(arg)
                    if full != -1:
                        print(f"{arg} is {full}", file=out)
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
                if rest and rest[0] == '-C':
                    completer_path = rest[1] if len(rest) > 1 else ''
                    cmd_name = rest[2] if len(rest) > 2 else ''
                    COMPLETIONS[cmd_name] = completer_path
                elif rest and rest[0] == '-r':
                    cmd_name = rest[1] if len(rest) > 1 else ''
                    COMPLETIONS.pop(cmd_name, None)
                elif rest and rest[0] == '-p':
                    cmd_name = rest[1] if len(rest) > 1 else ''
                    if cmd_name in COMPLETIONS:
                        path = COMPLETIONS[cmd_name]
                        print(f"complete -C '{path}' {cmd_name}", file=stdout_out or sys.stdout)
                    else:
                        print(f"complete: {cmd_name}: no completion specification", file=stderr_out or sys.stderr)

            elif command == 'jobs':
                reap_jobs()

                all_jobs = JOBS[:]  # preserve order

                for i, job in enumerate(all_jobs):
                    if i == len(all_jobs) - 1:
                        marker = '+'
                    elif i == len(all_jobs) - 2:
                        marker = '-'
                    else:
                        marker = ' '

                    status = "Done" if job.get('done') else "Running"
                    cmd = job['cmd']
                    print(f"[{job['num']}]{marker}  {status:<23} {cmd}")

            elif command == 'history':
                if rest:
                    if rest[0].isdigit():
                        history_item_count = len(HISTORY)
                        n = int(rest[0])
                        for i in range(history_item_count - n, history_item_count):
                            print(f"    {i + 1} {HISTORY[i]}", file=stdout_out or sys.stdout)
                    elif rest[0] == '-r' and len(rest) > 1:
                        hist_file = rest[1]
                        if os.path.isfile(hist_file) and os.access(hist_file, os.R_OK):
                            added_history = read_history_from_file(hist_file)
                            if added_history:
                                HISTORY.extend(added_history)
                    elif rest[0] == '-w' and len(rest) > 1:
                        hist_file = rest[1]
                        if not os.path.exists(hist_file):
                            write_history_to_file(hist_file, HISTORY)
                    elif rest[0] == '-a' and len(rest) > 1:
                        hist_file = rest[1]
                        new_entries = HISTORY[HISTORY_LAST_APPENDED:]
                        if new_entries:
                            try:
                                with open(hist_file, 'a', encoding='utf-8') as f:
                                    f.write('\n'.join(new_entries) + '\n')
                            except Exception:
                                pass
                        HISTORY_LAST_APPENDED = len(HISTORY)
                else:
                    for i, cmd in enumerate(HISTORY, 1):
                        print(f"    {i} {cmd}", file=stdout_out or sys.stdout)

            elif command == 'declare':
                if not rest:
                    pass  # no-op for now
                elif rest[0] == '-p':
                    var_name = rest[1] if len(rest) > 1 else ''
                    if var_name in VARIABLES:
                        print(f"declare -- {var_name}=\"{VARIABLES[var_name]}\"", file=stdout_out or sys.stdout)
                    else:
                        print(f"declare: {var_name}: not found", file=stderr_out or sys.stderr)
                else:
                    arg = rest[0]
                    if '=' in arg:
                        name, _, value = arg.partition('=')
                        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
                            VARIABLES[name] = value
                        else:
                            print(f"declare: `{arg}': not a valid identifier", file=stderr_out or sys.stderr)
                    else:
                        print(f"declare: `{arg}': not a valid identifier", file=stderr_out or sys.stderr)

            else:
                full = check_path_variable(command)
                if full != -1:
                    if background:
                        proc = subprocess.Popen(
                            [command, *rest],
                            executable=full,
                            stdout=stdout_out,
                            stderr=stderr_out
                        )
                        job_num = next_job_number()
                        JOBS.append({
                            'num': job_num,
                            'pid': proc.pid,
                            'cmd': ' '.join(args) + ' &',
                            'proc': proc,
                            'done': False,
                            'reported': False
                        })
                        print(f"[{job_num}] {proc.pid}")
                    else:
                        subprocess.run(
                            [command, *rest],
                            executable=full,
                            stdout=stdout_out,
                            stderr=stderr_out
                        )
                        reap_jobs()
                        print_done_jobs()
                else:
                    print(f"{command}: command not found", file=stderr_out or sys.stderr)

        finally:
            if stdout_out: stdout_out.close()
            if stderr_out: stderr_out.close()

if __name__ == "__main__":
    main()
