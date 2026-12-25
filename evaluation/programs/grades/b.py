LIMITS = [(80, "A"), (70, "B"), (60, "C"), (50, "D"), (0, "F")]
people = {}
for _ in range(int(input())):
    name, score = input().split()
    people[name] = int(score)
for name, score in people.items():
    print(name, next(grade for limit, grade in LIMITS if score >= limit))
print(f"average {sum(people.values()) / len(people):.2f}")
print("best", max(people, key=people.get))
