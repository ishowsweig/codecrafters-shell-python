import sys


def main():
    while True:
        sys.stdout.write("$ ")
        user_input = input()
        if user_input == 'exit':
            sys.exit(0)
        elif user_input.startswith('echo'):
            output = user_input.removeprefix('echo ')
            print(output)
        else:
            print(f"{user_input}: command not found")

if __name__ == "__main__":
    main()
