import sys

from transducer import LexerError, Transducer, format_run, tokenize

USAGE = 'Использование: python3 main.py ["выражение"] [--no-trace]'


def process(expression, show_trace=True):
    try:
        tokens = tokenize(expression)
    except LexerError as error:
        print(f"Выражение: {expression}")
        print(f"Ошибка! {error}.")
        return False

    result = Transducer().run(tokens, trace=show_trace)
    print(format_run(result, show_trace=show_trace, source=expression))
    return result.accepted


def repl(show_trace=True):
    while True:
        try:
            expression = input("Выражение: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if expression.lower() in ("", "exit", "quit"):
            return
        process(expression, show_trace)
        print()


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    show_trace = True
    if "--no-trace" in arguments:
        arguments.remove("--no-trace")
        show_trace = False

    if arguments:
        expression = " ".join(arguments)
        return 0 if process(expression, show_trace) else 1

    if sys.stdin.isatty():
        repl(show_trace)
        return 0

    lines = [line.strip() for line in sys.stdin if line.strip()]
    if not lines:
        print(USAGE)
        return 2

    success = True
    for number, expression in enumerate(lines, 1):
        if number > 1:
            print()
        success = process(expression, show_trace) and success
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
