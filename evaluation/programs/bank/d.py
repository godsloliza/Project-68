ids = []
balances = []


def index_of(name):
    return ids.index(name) if name in ids else -1


def run(line):
    parts = line.split()
    here = index_of(parts[1])
    if parts[0] == "open":
        if here >= 0:
            return False
        ids.append(parts[1])
        balances.append(0)
        return True
    if here < 0:
        return False
    if parts[0] == "deposit":
        balances[here] += int(parts[2])
        return True
    value = int(parts[-1])
    if balances[here] < value:
        return False
    if parts[0] == "move":
        there = index_of(parts[2])
        if there < 0:
            return False
        balances[there] += value
    balances[here] -= value
    return True


lines = int(input())
while lines > 0:
    if not run(input()):
        print("error")
    lines -= 1
total = 0
for i in range(len(ids)):
    print(f"{ids[i]} {balances[i]}")
    total += balances[i]
print(f"total {total}")
