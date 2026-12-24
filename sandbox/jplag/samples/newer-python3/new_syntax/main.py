from dataclasses import dataclass

type Number = int | float


@dataclass
class Box[T]:
    value: T


def describe(item):
    match item:
        case Box(value=int() | float() as number) if (half := number / 2) > 1:
            return f"{'big'} {half}"
        case [first, *rest]:
            return f"list {first} {len(rest)}"
        case _:
            return "other"


try:
    print(describe(Box(10)))
    print(describe([1, 2, 3]))
except* ValueError as group:
    print(group.exceptions)
