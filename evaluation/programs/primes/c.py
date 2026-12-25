a, b = map(int, input().split())
known = []
line = ""
total = 0
n = 2
while n <= b:
    prime = True
    for p in known:
        if p * p > n:
            break
        if n % p == 0:
            prime = False
            break
    if prime:
        known.append(n)
        if n >= a:
            line += str(n) + " "
            total += 1
    n += 1
if total:
    print(line.strip())
else:
    print("none")
print("count " + str(total))
