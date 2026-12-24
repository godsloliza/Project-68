import sys
from statistics import mean

n, *marks = map(int, sys.stdin.read().split())
marks = sorted(marks[:n])
print(*marks)
print(mean(marks) if marks else 0)
print(marks[-1])
