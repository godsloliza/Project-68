from statistics import median

input()
numbers = sorted(map(int, input().split()))
print(*numbers)
print(f"median {median(numbers):.1f}")
print("unique", len(set(numbers)))
