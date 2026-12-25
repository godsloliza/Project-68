n, m = map(int, input().split())
grid = [list(map(int, input().split())) for _ in range(n)]
for line in zip(*grid):
    print(*line)
print("sums", *map(sum, grid))
print("max", max(map(max, grid)))
