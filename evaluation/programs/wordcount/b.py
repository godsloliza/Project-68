from collections import Counter
import sys

_, *words = sys.stdin.read().split()
counted = Counter(words)
for word, times in sorted(counted.items(), key=lambda item: (-item[1], item[0])):
    print(word, times)
print("different", len(counted))
