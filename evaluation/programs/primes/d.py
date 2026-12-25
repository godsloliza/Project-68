from itertools import count, takewhile


def primes():
    yield 2
    for odd in count(3, 2):
        if all(odd % d for d in range(3, int(odd ** 0.5) + 1, 2)):
            yield odd


start, stop = map(int, input().split())
picked = [p for p in takewhile(lambda p: p <= stop, primes()) if p >= start]
print(*picked if picked else ["none"])
print("count", len(picked))
