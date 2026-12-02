import sys

from pda import (
    ACCEPTANCE_MODES,
    WordError,
    format_pda,
    format_run,
    parse_program,
    tokenize_word,
)

USAGE = (
    "Использование: python3 main.py [файл] "
    "[--accept final|empty] [--no-trace]"
)


class ArgumentError(ValueError):
    pass


def parse_arguments(arguments):
    show_trace = True
    acceptance = None
    files = []
    index = 0

    while index < len(arguments):
        argument = arguments[index]
        if argument == "--no-trace":
            show_trace = False
            index += 1
        elif argument == "--accept":
            if index + 1 >= len(arguments):
                raise ArgumentError(
                    "после --accept нужно указать final или empty"
                )
            acceptance = arguments[index + 1].lower()
            index += 2
        elif argument.startswith("--accept="):
            acceptance = argument.split("=", 1)[1].lower()
            index += 1
        elif argument.startswith("-"):
            raise ArgumentError(f"неизвестный параметр {argument!r}")
        else:
            files.append(argument)
            index += 1

    if len(files) > 1:
        raise ArgumentError("можно указать только один файл")
    if acceptance is not None and acceptance not in ACCEPTANCE_MODES:
        raise ArgumentError("--accept принимает только final или empty")

    return (files[0] if files else None), show_trace, acceptance


def read_source(filename):
    if filename is None:
        return sys.stdin.read()
    with open(filename, encoding="utf-8") as stream:
        return stream.read()


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    try:
        filename, show_trace, acceptance = parse_arguments(arguments)
    except ArgumentError as error:
        print(f"Ошибка! {error}")
        print(USAGE)
        return 2

    try:
        text = read_source(filename)
    except OSError as error:
        print(f"Ошибка! Не удалось прочитать файл: {error}")
        return 2

    try:
        program = parse_program(text)
    except ValueError as error:
        print(f"Ошибка! {error}")
        return 1

    mode = acceptance or program.pda.acceptance
    print("=== Автомат с магазинной памятью ===")
    print(format_pda(program.pda, mode))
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

        result = program.pda.run(word, trace=show_trace, acceptance=mode)
        accepted += result.accepted
        print(format_run(result, show_trace=show_trace))

    print()
    print(f"Итого: принято {accepted} из {len(program.words)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
