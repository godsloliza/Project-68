def merge_sort(items):
    if len(items) < 2:
        return items
    half = len(items) // 2
    left, right = merge_sort(items[:half]), merge_sort(items[half:])
    merged = []
    while left and right:
        merged.append(left.pop(0) if left[0] <= right[0] else right.pop(0))
    return merged + left + right


n = int(input())
data = merge_sort([int(x) for x in input().split()])
print(" ".join(str(x) for x in data))
m = (data[(n - 1) // 2] + data[n // 2]) / 2
print("median", round(m, 1))
seen = {}
for x in data:
    seen[x] = True
print("unique", len(seen))
