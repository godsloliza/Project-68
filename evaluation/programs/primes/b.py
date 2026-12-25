first, last = [int(part) for part in input().split()]
sieve = [True] * (last + 1)
sieve[0] = False
if last >= 1:
    sieve[1] = False
for base in range(2, int(last ** 0.5) + 1):
    if sieve[base]:
        for multiple in range(base * base, last + 1, base):
            sieve[multiple] = False
answer = [str(i) for i in range(first, last + 1) if sieve[i]]
print(" ".join(answer) or "none")
print(f"count {len(answer)}")
