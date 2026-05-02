import sys
import os
import subprocess

BUILTIN_COMMANDS=['exit', 'echo', 'type', 'pwd', 'cd']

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
                if os.access(full_path, os.X_OK):  # ← executable check
                    return full_path
    return -1

def main():
    while True:
        sys.stdout.write("$ ")
        user_input = input()

        # Command: exit
        if user_input == 'exit':
            sys.exit(0)

        # Command: echo
        elif user_input.startswith('echo'):
            output = user_input.removeprefix('echo ')
            print(output)

        # Command: type
        elif user_input.startswith('type'):
            arg = user_input.removeprefix('type ')
            if arg in BUILTIN_COMMANDS:
                print(f"{arg} is a shell builtin")
            elif check_path_variable(arg) != -1:
                print(f'{arg} is {check_path_variable(arg)}')
            else:
                print(f"{arg}: not found")

        # Command: pwd
        elif user_input.strip() == 'pwd':
            print(os.getcwd())

        elif user_input.startswith('cd'):
            path = user_input.removeprefix('cd').strip()
            if path == '~' or path.startswith('~/'):
                home = os.environ.get('HOME', '')
                path = home + path[1:]
            if os.path.isdir(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory")

        else:
            (command, *args) = user_input.split()
            full_path = check_path_variable(command)
            if full_path != -1:
                subprocess.run([command, *args], executable=full_path)
            else:
                print(f"{user_input}: command not found")

if __name__ == "__main__":
    main()
