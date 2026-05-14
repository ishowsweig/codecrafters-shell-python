import sys
import os
import subprocess

BUILTIN_COMMANDS = ['exit', 'echo', 'type', 'pwd', 'cd']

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
        if not args:
            continue

        command = args