hits = 0
for _ in range(int(input())):
    word = input().strip()
    plain = word.lower()
    good = plain == plain[::-1]
    hits += good
    print(word, "yes" if good else "no")
print("total", hits)
