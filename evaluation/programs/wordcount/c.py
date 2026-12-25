n = int(input())
words = sorted(input().split()[:n])
groups = []
previous = None
for w in words:
    if w != previous:
        groups.append([w, 0])
        previous = w
    groups[-1][1] += 1
kinds = len(groups)
while groups:
    best = groups[0]
    for g in groups[1:]:
        if g[1] > best[1]:
            best = g
    print(best[0], best[1])
    groups.remove(best)
print("different", kinds)
