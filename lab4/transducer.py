"""МП-преобразователь арифметических выражений в обратную польскую запись.

Грамматика (LL(1)) с действиями перевода:

    E  -> T E'
    E' -> + T {+} E' | - T {-} E' | eps
    T  -> F T'
    T' -> * F {*} T' | / F {/} T' | eps
    F  -> num {num} | ( E )

Действия {x} откладываются в магазине маркерами @x и выполняются
λ-переходами, когда маркер оказывается на вершине.
"""

from __future__ import annotations

from dataclasses import dataclass

LAMBDA = "λ"
START_STATE = "q0"
FINAL_STATE = "qf"
START_STACK = "Z"
INITIAL_STACK = ("E", START_STACK)

OPERATORS = set("+-*/()")


class LexerError(ValueError):
    """Ошибка разбора входной строки на токены."""


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    position: int


@dataclass(frozen=True)
class Rule:
    state: str
    lookahead: str | None
    top: str
    next_state: str
    replacement: tuple[str, ...]
    output: tuple[str, ...]
    consume: bool = False


@dataclass(frozen=True)
class Configuration:
    state: str
    index: int
    stack: tuple[str, ...]
    output: tuple[str, ...]


@dataclass
class Step:
    config: Configuration
    rule: Rule | None = None
    initial: bool = False


@dataclass
class RunResult:
    tokens: list[Token]
    accepted: bool
    output: tuple[str, ...]
    reason: str | None
    trace: list[Step]
    final: Configuration


def tokenize(text: str) -> list[Token]:
    """Разбить выражение на терминалы num, +, -, *, /, (, )."""
    tokens = []
    index = 0
    while index < len(text):
        char = text[index]
        if char.isspace():
            index += 1
            continue
        if char in "0123456789":
            start = index
            while index < len(text) and text[index] in "0123456789":
                index += 1
            tokens.append(Token("num", text[start:index], start + 1))
            continue
        if char in OPERATORS:
            tokens.append(Token(char, char, index + 1))
            index += 1
            continue
        raise LexerError(
            f"позиция {index + 1}: недопустимый символ {char!r}"
        )
    if not tokens:
        raise LexerError("выражение пустое")
    return tokens


def _rules() -> list[Rule]:
    return [
        Rule(START_STATE, None, "E", START_STATE, ("T", "E'"), ()),
        Rule(
            START_STATE, "+", "E'", START_STATE,
            ("T", "@+", "E'"), (), consume=True,
        ),
        Rule(
            START_STATE, "-", "E'", START_STATE,
            ("T", "@-", "E'"), (), consume=True,
        ),
        Rule(START_STATE, None, "E'", START_STATE, (), ()),
        Rule(START_STATE, None, "T", START_STATE, ("F", "T'"), ()),
        Rule(
            START_STATE, "*", "T'", START_STATE,
            ("F", "@*", "T'"), (), consume=True,
        ),
        Rule(
            START_STATE, "/", "T'", START_STATE,
            ("F", "@/", "T'"), (), consume=True,
        ),
        Rule(START_STATE, None, "T'", START_STATE, (), ()),
        Rule(
            START_STATE, "num", "F", START_STATE,
            (), ("num",), consume=True,
        ),
        Rule(
            START_STATE, "(", "F", START_STATE,
            ("E", ")"), (), consume=True,
        ),
        Rule(
            START_STATE, ")", ")", START_STATE,
            (), (), consume=True,
        ),
        Rule(START_STATE, None, "Z", FINAL_STATE, (), ()),
        Rule(START_STATE, None, "@+", START_STATE, (), ("+",)),
        Rule(START_STATE, None, "@-", START_STATE, (), ("-",)),
        Rule(START_STATE, None, "@*", START_STATE, (), ("*",)),
        Rule(START_STATE, None, "@/", START_STATE, (), ("/",)),
    ]


class Transducer:
    def __init__(self):
        self.rules = _rules()
        self.transitions = {}
        for rule in self.rules:
            key = (rule.state, rule.lookahead, rule.top)
            if key in self.transitions:
                raise ValueError(f"Неоднозначный переход {key!r}")
            self.transitions[key] = rule

    def run(self, tokens, max_steps=100000, trace=True) -> RunResult:
        start = Configuration(START_STATE, 0, INITIAL_STACK, ())
        config = start
        steps = [Step(start, initial=True)] if trace else []
        seen = {self._key(config)}
        accepted = False
        reason = None

        while True:
            if config.state == FINAL_STATE:
                accepted = True
                break

            if not config.stack:
                reason = "магазин пуст"
                break

            lookahead = (
                tokens[config.index].kind
                if config.index < len(tokens)
                else None
            )
            top = config.stack[0]

            rule = self.transitions.get((config.state, lookahead, top))
            if rule is None and lookahead is not None and top != START_STACK:
                rule = self.transitions.get((config.state, None, top))
            if rule is None:
                reason = self._stuck_reason(config, tokens)
                break

            emitted = []
            for symbol in rule.output:
                if symbol == "num":
                    emitted.append(tokens[config.index].value)
                else:
                    emitted.append(symbol)

            next_index = (
                config.index + 1
                if rule.consume
                else config.index
            )
            next_config = Configuration(
                rule.next_state,
                next_index,
                rule.replacement + config.stack[1:],
                config.output + tuple(emitted),
            )
            step = Step(next_config, rule)

            if self._key(next_config) in seen:
                if trace:
                    steps.append(step)
                reason = "зацикливание: конфигурация повторяется"
                break
            if len(seen) >= max_steps:
                reason = f"превышен предел числа тактов ({max_steps})"
                break

            if trace:
                steps.append(step)
            seen.add(self._key(next_config))
            config = next_config

        return RunResult(
            list(tokens), accepted, config.output, reason, steps, config
        )

    @staticmethod
    def _key(config):
        return (config.state, config.index, config.stack)

    def _stuck_reason(self, config, tokens) -> str:
        lookahead = (
            tokens[config.index].value
            if config.index < len(tokens)
            else None
        )
        top = config.stack[0] if config.stack else None

        if top is None:
            return "магазин пуст"
        if top in ("E", "T", "F"):
            if lookahead is None:
                return "неожиданный конец выражения: ожидался операнд"
            if lookahead == ")":
                return (
                    "ожидался операнд перед ')': пустые скобки или "
                    "пропущен операнд"
                )
            return f"ожидался операнд, а получен {lookahead!r}"
        if top == ")":
            if lookahead is None:
                return "не закрыта скобка: ожидалась ')'"
            return f"ожидалась ')', а получен {lookahead!r}"
        if top == "Z":
            if lookahead == ")":
                return "лишняя закрывающая скобка"
            if lookahead is not None:
                return f"лишний токен {lookahead!r} после конца выражения"
            return "автомат остановился, не достигнув конечного состояния"
        if config.index == 0 and lookahead is not None:
            return f"выражение не может начинаться с {lookahead!r}"
        if lookahead is None:
            return f"неожиданный конец выражения (вершина стека: {top})"
        return f"неожиданный токен {lookahead!r} (вершина стека: {top})"


def format_tokens(tokens) -> str:
    if not tokens:
        return LAMBDA
    return " ".join(token.value for token in tokens)


def format_stack(stack) -> str:
    if not stack:
        return LAMBDA
    return " ".join(stack)


def format_output(output) -> str:
    if not output:
        return LAMBDA
    return " ".join(output)


def format_rule(rule: Rule) -> str:
    symbol = rule.lookahead if rule.lookahead is not None else LAMBDA
    replacement = format_stack(rule.replacement)
    text = f"δ({rule.state}, {symbol}, {rule.top}) → {replacement}"
    if rule.output:
        text += f", вывод: {format_stack(rule.output)}"
    return text


def format_configuration(config: Configuration, tokens) -> str:
    rest = format_tokens(tokens[config.index:])
    return (
        f"({config.state}, {rest}, стек: {format_stack(config.stack)}, "
        f"вывод: {format_output(config.output)})"
    )


def format_run(result: RunResult, show_trace=True, source=None) -> str:
    text = source if source is not None else format_tokens(result.tokens)
    lines = [f"Выражение: {text}"]
    if show_trace:
        for index, step in enumerate(result.trace):
            if step.initial:
                lines.append("  " + format_configuration(step.config, result.tokens))
                continue
            prefix = "  └─" if index == len(result.trace) - 1 else "  ├─"
            lines.append(
                f"{prefix} {format_configuration(step.config, result.tokens)}"
                f"   [{format_rule(step.rule)}]"
            )
    if result.accepted:
        lines.append(f"ОПЗ: {format_output(result.output)}")
    else:
        lines.append(f"Ошибка! {result.reason}.")
    return "\n".join(lines)
