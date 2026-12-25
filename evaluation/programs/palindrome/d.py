def mirrored(s, left, right):
    if left >= right:
        return True
    if s[left] != s[right]:
        return False
    return mirrored(s, left + 1, right - 1)


count = int(input())
found = []
for k in range(count):
    raw = input().strip()
    if mirrored(raw.casefold(), 0, len(raw) - 1):
        found.append(raw)
        print(raw + " yes")
    else:
        print(raw + " no")
print("total " + str(len(found)))
