"""Детерминированный автомат с магазинной памятью (ДМПА).

Модуль разбирает описание автомата из текста, проверяет корректность
переходов и моделирует работу автомата по тактам.
"""

from __future__ import annotations

from dataclasses import dataclass

LAMBDA = "λ"
_EMPTY_TOKENS = {"eps", "epsilon", "lambda", "λ", "ε"}

ACCEPT_FINAL = "final"
ACCEPT_EMPTY = "empty"
ACCEPTANCE_MODES = (ACCEPT_FINAL, ACCEPT_EMPTY)

_DIRECTIVES = {
    "states",
    "alphabet",
    "input",
    "stack",
    "stack-alphabet",
    "start",
    "stack-start",
    "start-stack",
    "accepting",
    "acceptance",
    "accept",
}
_ALIASES = {
    "input": "alphabet",
    "stack-alphabet": "stack",
    "start-stack": "stack-start",
    "accept": "acceptance",
}
_REQUIRED = ("states", "alphabet", "stack", "start", "stack-start", "accepting")


class WordError(ValueError):
    """Цепочка содержит символ, которого нет во входном алфавите."""


@dataclass(frozen=True)
class Configuration:
    """Мгновенное описание автомата: (q, w, α)."""

    state: str
    rest: tuple[str, ...]
    stack: tuple[str, ...]


@dataclass(frozen=True)
class Transition:
    target: str
    replacement: tuple[str, ...]


@dataclass
class Step:
    """Один такт работы автомата (или начальная конфигурация)."""

    config: Configuration
    symbol: str | None = None
    top: str | None = None
    source: str | None = None
    target: str | None = None
    replacement: tuple[str, ...] = ()
    initial: bool = False


@dataclass
class RunResult:
    word: tuple[str, ...]
    accepted: bool
    reason: str | None
    trace: list[Step]
    final: Configuration
    acceptance: str = ACCEPT_FINAL


@dataclass
class Program:
    pda: "PDA"
    words: list[str]


def _is_empty(token: str) -> bool:
    return token.lower() in _EMPTY_TOKENS


def _strip_comment(raw: str) -> str:
    return raw.split("#", 1)[0].strip()


def _sorted(items):
    return sorted(items, key=str)


def format_sequence(sequence) -> str:
    """Записать входную цепочку; пустая цепочка — λ."""
    sequence = tuple(sequence)
    if not sequence:
        return LAMBDA
    if all(len(symbol) == 1 for symbol in sequence):
        return "".join(sequence)
    return " ".join(sequence)


def format_stack(sequence) -> str:
    """Записать содержимое магазина (вершина слева)."""
    sequence = tuple(sequence)
    if not sequence:
        return LAMBDA
    return " ".join(sequence)


def format_configuration(config: Configuration) -> str:
    return (
        f"({config.state}, {format_sequence(config.rest)}, "
        f"{format_stack(config.stack)})"
    )


def describe_acceptance(acceptance: str) -> str:
    if acceptance == ACCEPT_EMPTY:
        return "конечное состояние + пустой магазин"
    return "конечное состояние (содержимое магазина не учитывается)"


class PDA:
    """Детерминированный автомат с магазинной памятью."""

    def __init__(
        self,
        states,
        input_alphabet,
        stack_alphabet,
        transitions,
        start,
        start_stack,
        accepting,
        acceptance=ACCEPT_FINAL,
    ):
        self.states = set(states)
        self.input_alphabet = set(input_alphabet)
        self.stack_alphabet = set(stack_alphabet)
        self.start = start
        self.start_stack = start_stack
        self.accepting = set(accepting)
        self.acceptance = self._check_acceptance(acceptance)

        if not self.states:
            raise ValueError("Множество состояний Q не может быть пустым")
        if not self.input_alphabet:
            raise ValueError("Входной алфавит V не может быть пустым")
        if not self.stack_alphabet:
            raise ValueError("Алфавит магазина Z не может быть пустым")
        if not self.accepting:
            raise ValueError("Множество конечных состояний F не может быть пустым")
        if self.start not in self.states:
            raise ValueError(f"Начальное состояние {self.start!r} отсутствует в Q")
        if self.start_stack not in self.stack_alphabet:
            raise ValueError(
                f"Начальный символ магазина {self.start_stack!r} отсутствует в Z"
            )
        if not self.accepting <= self.states:
            raise ValueError("Конечные состояния должны входить в Q")

        self.transitions = {}
        for (state, symbol, top), move in transitions.items():
            if state not in self.states:
                raise ValueError(f"Переход из неизвестного состояния {state!r}")
            if top not in self.stack_alphabet:
                raise ValueError(
                    f"Верхний символ магазина {top!r} отсутствует в Z"
                )
            if symbol is not None and symbol not in self.input_alphabet:
                raise ValueError(
                    f"Символ {symbol!r} отсутствует во входном алфавите V"
                )
            if move.target not in self.states:
                raise ValueError(
                    f"Переход в неизвестное состояние {move.target!r}"
                )
            if not set(move.replacement) <= self.stack_alphabet:
                raise ValueError("Замена магазина содержит символ вне Z")
            self.transitions[(state, symbol, top)] = move

        lambda_pairs = {
            (state, top)
            for (state, symbol, top) in self.transitions
            if symbol is None
        }
        symbol_pairs = {
            (state, top)
            for (state, symbol, top) in self.transitions
            if symbol is not None
        }
        self.mixed = sorted(
            lambda_pairs & symbol_pairs,
            key=lambda pair: (pair[0], pair[1]),
        )

    @staticmethod
    def _check_acceptance(acceptance):
        value = str(acceptance).lower()
        if value not in ACCEPTANCE_MODES:
            raise ValueError(
                "Режим допуска должен быть final или empty, "
                f"а не {acceptance!r}"
            )
        return value

    def delta(self, state, symbol, top):
        """Вернуть правило δ(q, a, z) или None."""
        return self.transitions.get((state, symbol, top))

    def step(self, config: Configuration) -> Step | None:
        """Выполнить один такт; None — если такт невозможен.

        Если для текущей пары (q, z) заданы и λ-переход, и переход по
        символу, при непустом входе выбирается переход по символу.  Так
        устроен, например, автомат из §3.1.1 для языка 0^n1^n.
        """
        if not config.stack:
            return None
        top = config.stack[0]

        if config.rest:
            move = self.delta(config.state, config.rest[0], top)
            if move is not None:
                return self._make_step(config, config.rest[0], top, move)

        move = self.delta(config.state, None, top)
        if move is not None:
            return self._make_step(config, None, top, move)
        return None

    def _make_step(self, config, symbol, top, move) -> Step:
        rest = config.rest[1:] if symbol is not None else config.rest
        stack = move.replacement + config.stack[1:]
        return Step(
            config=Configuration(move.target, rest, stack),
            symbol=symbol,
            top=top,
            source=config.state,
            target=move.target,
            replacement=move.replacement,
        )

    def _accepts(self, config: Configuration, acceptance: str) -> bool:
        if config.rest or config.state not in self.accepting:
            return False
        if acceptance == ACCEPT_EMPTY:
            return not config.stack
        return True

    def run(self, word, max_steps=100000, trace=True, acceptance=None) -> RunResult:
        """Проверить цепочку и вернуть вердикт, причину и трассу."""
        mode = (
            self._check_acceptance(acceptance)
            if acceptance is not None
            else self.acceptance
        )
        word = tuple(word)
        start = Configuration(self.start, word, (self.start_stack,))

        unknown = [symbol for symbol in word if symbol not in self.input_alphabet]
        if unknown:
            reason = (
                f"символ {unknown[0]!r} не входит во входной алфавит "
                f"V = {{{', '.join(_sorted(self.input_alphabet))}}}"
            )
            steps = [Step(start, initial=True)] if trace else []
            return RunResult(word, False, reason, steps, start, mode)

        config = start
        steps = [Step(start, initial=True)] if trace else []
        seen = {start}
        accepted = False
        reason = None

        while True:
            if self._accepts(config, mode):
                accepted = True
                break

            nxt = self.step(config)
            if nxt is None:
                reason = self._stuck_reason(config, mode)
                break

            if nxt.config in seen:
                if trace:
                    steps.append(nxt)
                reason = (
                    "зацикливание λ-тактов: автомат возвращается "
                    "в уже пройденную конфигурацию"
                )
                break

            if len(seen) >= max_steps:
                reason = f"превышен предел числа тактов ({max_steps})"
                break

            if trace:
                steps.append(nxt)
            seen.add(nxt.config)
            config = nxt.config

        return RunResult(word, accepted, reason, steps, config, mode)

    def _stuck_reason(self, config: Configuration, acceptance: str) -> str:
        state = config.state
        if not config.rest:
            if acceptance == ACCEPT_EMPTY:
                if state in self.accepting:
                    return (
                        f"цепочка прочитана, состояние {state} конечное, "
                        f"но магазин не пуст: {format_stack(config.stack)}"
                    )
                if not config.stack:
                    return (
                        f"цепочка прочитана, магазин пуст, но состояние "
                        f"{state} не входит в множество конечных состояний F"
                    )
                return (
                    f"цепочка прочитана, но состояние {state} не входит "
                    "в множество конечных состояний F, и магазин не пуст"
                )
            if not config.stack:
                return (
                    f"цепочка прочитана, магазин пуст, но состояние {state} "
                    "не входит в множество конечных состояний F"
                )
            return (
                f"цепочка прочитана, но состояние {state} не входит "
                "в множество конечных состояний F"
            )
        if not config.stack:
            return (
                "магазин пуст, а цепочка не дочитана: осталось "
                f"{format_sequence(config.rest)}"
            )
        return (
            f"нет правила перехода δ({state}, {config.rest[0]}, "
            f"{config.stack[0]}) для текущей конфигурации"
        )


def tokenize_word(text: str, alphabet) -> tuple[str, ...]:
    """Разбить строку на символы входного алфавита."""
    text = text.strip()
    if _is_empty(text):
        return ()

    alphabet = set(alphabet)
    tokens = text.split()
    if len(tokens) == 1:
        token = tokens[0]
        if token in alphabet:
            return (token,)
        characters = tuple(token)
        if all(symbol in alphabet for symbol in characters):
            return characters
        bad = next(
            (symbol for symbol in characters if symbol not in alphabet),
            token,
        )
    else:
        bad_tokens = [token for token in tokens if token not in alphabet]
        if not bad_tokens:
            return tuple(tokens)
        bad = bad_tokens[0]

    raise WordError(
        f"символ {bad!r} не входит во входной алфавит "
        f"V = {{{', '.join(_sorted(alphabet))}}}"
    )


def format_pda(pda: PDA, acceptance=None) -> str:
    mode = pda.acceptance if acceptance is None else acceptance
    lines = [
        f"  Множество состояний Q:     {', '.join(_sorted(pda.states))}",
        f"  Входной алфавит V:         {', '.join(_sorted(pda.input_alphabet))}",
        f"  Алфавит магазина Z:        {', '.join(_sorted(pda.stack_alphabet))}",
        f"  Начальное состояние:       {pda.start}",
        f"  Начальный символ магазина: {pda.start_stack}",
        f"  Конечные состояния F:      {', '.join(_sorted(pda.accepting))}",
        f"  Режим допуска:             {describe_acceptance(mode)}",
        "  Функция переходов:",
    ]
    if not pda.transitions:
        lines.append("    (переходов нет)")
    ordered = sorted(
        pda.transitions.items(),
        key=lambda item: (
            item[0][0],
            item[0][1] is None,
            item[0][1] or "",
            item[0][2],
        ),
    )
    for (state, symbol, top), move in ordered:
        lines.append(
            f"    δ({state}, {symbol if symbol is not None else LAMBDA}, {top})"
            f" = ({move.target}, {format_stack(move.replacement)})"
        )
    for state, top in pda.mixed:
        lines.append(
            f"  Примечание: для ({state}, {top}) заданы λ- и символьный "
            "переходы; при непустом входе выбирается переход по символу."
        )
    return "\n".join(lines)


def _trace_lines(result: RunResult) -> list[str]:
    lines = []
    for index, step in enumerate(result.trace):
        if step.initial:
            lines.append("  " + format_configuration(step.config))
            continue
        prefix = "  └─" if index == len(result.trace) - 1 else "  ├─"
        symbol = step.symbol if step.symbol is not None else LAMBDA
        lines.append(
            f"{prefix} {format_configuration(step.config)}"
            f"   [δ({step.source}, {symbol}, {step.top}) = "
            f"({step.target}, {format_stack(step.replacement)})]"
        )
    return lines


def format_run(result: RunResult, show_trace=True) -> str:
    word = format_sequence(result.word)
    title = "λ (пустая цепочка)" if word == LAMBDA else f"«{word}»"
    lines = [f"Цепочка: {title}"]
    if show_trace:
        lines.extend(_trace_lines(result))
    if result.accepted:
        if result.acceptance == ACCEPT_EMPTY:
            lines.append(
                f"  РЕЗУЛЬТАТ: ПРИНЯТА — конечное состояние "
                f"{result.final.state}, магазин пуст."
            )
        else:
            lines.append(
                f"  РЕЗУЛЬТАТ: ПРИНЯТА — конечное состояние "
                f"{result.final.state} (содержимое магазина не учитывается)."
            )
    else:
        lines.append("  РЕЗУЛЬТАТ: НЕ ПРИНЯТА.")
        lines.append(f"  Причина: {result.reason}.")
    return "\n".join(lines)


def parse_program(text: str) -> Program:
    """Разобрать описание автомата и список цепочек."""
    values = {}
    rules = {}
    rule_lines = {}
    words = []
    section = None
    has_strings = False
    has_transitions = False

    for lineno, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw)
        if not line:
            continue
        parts = line.split()
        key = parts[0].lower()

        if key in _DIRECTIVES:
            if section in ("transitions", "strings"):
                raise ValueError(
                    f"Строка {lineno}: директива {parts[0]!r} должна стоять "
                    "до разделов transitions и strings"
                )
            name = _ALIASES.get(key, key)
            if name in values:
                raise ValueError(
                    f"Строка {lineno}: повторная директива {parts[0]!r}"
                )
            if len(parts) < 2:
                raise ValueError(
                    f"Строка {lineno}: у директивы {parts[0]!r} нет значений"
                )
            values[name] = parts[1:]
            continue

        if key == "transitions":
            if has_transitions:
                raise ValueError(f"Строка {lineno}: повторный раздел transitions")
            missing = [name for name in _REQUIRED if name not in values]
            if missing:
                raise ValueError(
                    f"Строка {lineno}: до transitions нужно задать директивы "
                    + ", ".join(missing)
                )
            has_transitions = True
            section = "transitions"
            continue

        if key == "strings":
            if has_strings:
                raise ValueError(f"Строка {lineno}: повторный раздел strings")
            has_strings = True
            section = "strings"
            continue

        if section == "transitions":
            _parse_rule(lineno, parts, values, rules, rule_lines)
        elif section == "strings":
            words.append(line)
        else:
            raise ValueError(
                f"Строка {lineno}: неизвестная директива {parts[0]!r}"
            )

    missing = [name for name in _REQUIRED if name not in values]
    if missing:
        raise ValueError(
            "Обязательны директивы: " + ", ".join(_REQUIRED)
            + (f" (нет: {', '.join(missing)})" if missing else "")
        )
    if not has_transitions:
        raise ValueError("Отсутствует раздел transitions")
    if not has_strings:
        raise ValueError("Отсутствует раздел strings")

    for name in ("start", "stack-start"):
        if len(values[name]) != 1:
            raise ValueError(f"Директива {name} должна содержать одно значение")

    acceptance = ACCEPT_FINAL
    if "acceptance" in values:
        if len(values["acceptance"]) != 1:
            raise ValueError(
                "Директива acceptance должна содержать одно значение: "
                "final или empty"
            )
        acceptance = values["acceptance"][0].lower()
        if acceptance not in ACCEPTANCE_MODES:
            raise ValueError(
                "Директива acceptance: ожидается final или empty, "
                f"а не {values['acceptance'][0]!r}"
            )

    transitions = {}
    for key_, (target, replacement) in rules.items():
        transitions[key_] = Transition(target, replacement)

    pda = PDA(
        values["states"],
        values["alphabet"],
        values["stack"],
        transitions,
        values["start"][0],
        values["stack-start"][0],
        values["accepting"],
        acceptance,
    )
    return Program(pda, words)


def _parse_rule(lineno, parts, values, rules, rule_lines):
    if len(parts) < 5:
        raise ValueError(
            f"Строка {lineno}: нужен формат "
            "'состояние символ верх состояние замена…' "
            "(пустая замена записывается как eps)"
        )

    state, symbol, top, target = parts[0], parts[1], parts[2], parts[3]
    replacement_tokens = parts[4:]

    states = set(values.get("states", []))
    alphabet = set(values.get("alphabet", []))
    stack_alphabet = set(values.get("stack", []))

    if state not in states:
        raise ValueError(f"Строка {lineno}: неизвестное состояние {state!r}")
    if target not in states:
        raise ValueError(f"Строка {lineno}: неизвестное состояние {target!r}")
    if top not in stack_alphabet:
        raise ValueError(
            f"Строка {lineno}: символ магазина {top!r} отсутствует в Z"
        )

    if _is_empty(symbol):
        symbol = None
    elif symbol not in alphabet:
        raise ValueError(
            f"Строка {lineno}: символ {symbol!r} отсутствует во входном "
            "алфавите V"
        )

    replacement = _parse_replacement(
        lineno, replacement_tokens, stack_alphabet
    )

    key = (state, symbol, top)
    if key in rules:
        raise ValueError(
            f"Строка {lineno}: повторное правило для "
            f"({state}, {symbol if symbol is not None else LAMBDA}, {top}); "
            f"впервые задано в строке {rule_lines[key]}. "
            "ДМПА не может иметь два перехода из одной конфигурации"
        )
    rules[key] = (target, replacement)
    rule_lines[key] = lineno


def _parse_replacement(lineno, tokens, stack_alphabet):
    if len(tokens) == 1 and _is_empty(tokens[0]):
        return ()
    if len(tokens) == 1 and tokens[0] not in stack_alphabet:
        characters = tuple(tokens[0])
        if characters and all(symbol in stack_alphabet for symbol in characters):
            return characters
    bad = [token for token in tokens if token not in stack_alphabet]
    if bad:
        raise ValueError(
            f"Строка {lineno}: символ {bad[0]!r} отсутствует в алфавите "
            "магазина Z"
        )
    return tuple(tokens)
