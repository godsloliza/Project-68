n = int(input())
values = [int(input()) for _ in range(n)]
if n == 0:
    print("empty")
else:
    print("average", round(sum(values) / n, 2))
    print("highest", max(values))
    counts = {}
    for value in values:
        key = min(value // 20, 4)
        counts[key] = counts.get(key, 0) + 1
    for key in range(5):
        print(key * 20, "*" * counts.get(key, 0))
