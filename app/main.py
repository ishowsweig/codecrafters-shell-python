import sys


def main():
    while True:
        sys.stdout.write("$ ")
        user_input = input()
        if user_input == 'exit':
            sys.exit(0)
        print(f"{user_input}: command not found")

if __name__ == "__main__":
    main()
