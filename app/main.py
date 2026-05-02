import sys
import os
import subprocess

BUILTIN_COMMANDS = ['exit', 'echo', 'type', 'pwd', 'cd']

def parse_args(input_str):
    """Parse a command string into a list of arguments, handling single quotes."""
    args = []
    current = ''
    in_single_quote = False
    i = 0

    while i < len(input_str):
        char = input_str[i]

        if in_single_quote:
            if char == "'":
                in_single_quote = False  # Close the quote, don't add the quote char
            else:
                current += char  # Everything inside quotes is literal
        else:
            if char == "'":
                in_single_quote = True  # Open a quote, don't add the quote char
            elif char == ' ':
                if current:  # Only split on spaces outside quotes
                    args.append(current)
                    current = ''
            else:
                current += char

        i += 1

    if current:  # Don't forget the last argument
        args.append(current)

    return args

def check_path_variable(command):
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

        command = args[0]
        rest = args[1:]

        if command == 'exit':
            sys.exit(0)

        elif command == 'echo':
            print(' '.join(rest))

        elif command == 'type':
            arg = rest[0] if rest else ''
            if arg in BUILTIN_COMMANDS:
                print(f"{arg} is a shell builtin")
            elif check_path_variable(arg) != -1:
                print(f'{arg} is {check_path_variable(arg)}')
            else:
                print(f"{arg}: not found")

        elif command == 'pwd':
            print(os.getcwd())

        elif command == 'cd':
            path = rest[0] if rest else ''
            if path == '~' or path.startswith('~/'):
                home = os.environ.get('HOME', '')
                path = home + path[1:]
            if os.path.isdir(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory")

        else:
            full_path = check_path_variable(command)
            if full_path != -1:
                subprocess.run([command, *rest], executable=full_path)
            else:
                print(f"{user_input}: command not found")

if __name__ == "__main__":
    main()