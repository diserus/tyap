import sys

from pda import WordError, format_pda, format_run, parse_program, tokenize_word

USAGE = "Использование: python3 main.py [файл] [--no-trace]"


def read_source(arguments):
    if not arguments:
        return sys.stdin.read()
    with open(arguments[0], encoding="utf-8") as stream:
        return stream.read()


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    show_trace = True
    if "--no-trace" in arguments:
        arguments.remove("--no-trace")
        show_trace = False
    if len(arguments) > 1:
        print(USAGE)
        return 2

    try:
        text = read_source(arguments)
    except OSError as error:
        print(f"Ошибка! Не удалось прочитать файл: {error}")
        return 2

    try:
        program = parse_program(text)
    except ValueError as error:
        print(f"Ошибка! {error}")
        return 1

    print("=== Автомат с магазинной памятью ===")
    print(format_pda(program.pda))
    print()
    print(f"=== Проверка цепочек ({len(program.words)}) ===")

    accepted = 0
    for number, raw in enumerate(program.words, 1):
        print()
        print(f"[{number}] ", end="")
        try:
            word = tokenize_word(raw, program.pda.input_alphabet)
        except WordError as error:
            print(f"Цепочка: «{raw}»")
            print("  РЕЗУЛЬТАТ: НЕ ПРИНЯТА.")
            print(f"  Причина: {error}.")
            continue

        result = program.pda.run(word, trace=show_trace)
        accepted += result.accepted
        print(format_run(result, show_trace=show_trace))

    print()
    print(f"Итого: принято {accepted} из {len(program.words)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
