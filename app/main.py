import sys

BUILTIN_COMMANDS=['exit', 'echo', 'type']


def main():
    while True:
        sys.stdout.write("$ ")
        user_input = input()

        if user_input == 'exit':
            sys.exit(0)

        elif user_input.startswith('echo'):
            output = user_input.removeprefix('echo ')
            print(output)

        elif user_input.startswith('type'):
            arg = user_input.removeprefix('type ')
            if arg in BUILTIN_COMMANDS:
                print(f"{arg} is a shell builtin")
            else:
                print(f"{arg}: not found")

        else:
            print(f"{user_input}: command not found")

if __name__ == "__main__":
    main()
