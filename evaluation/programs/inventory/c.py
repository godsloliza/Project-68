names = []
amounts = []


def find(name):
    for i, known in enumerate(names):
        if known == name:
            return i
    names.append(name)
    amounts.append(0)
    return len(names) - 1


n = int(input())
while n:
    n -= 1
    command, name, *rest = input().split()
    where = find(name)
    if command == "show":
        print(f"{name} {amounts[where]}")
        continue
    change = int(rest[0])
    if command == "sell":
        change = -change
    if amounts[where] + change < 0:
        print("not enough")
    else:
        amounts[where] += change
        if command == "sell":
            print("ok")
print("items", sum(a > 0 for a in amounts))
