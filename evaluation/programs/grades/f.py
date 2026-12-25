def get_grade(score):
    if score < 50:
        return "F"
    elif score < 60:
        return "D"
    elif score < 70:
        return "C"
    elif score < 80:
        return "B"
    else:
        return "A"


count = int(input())
total = 0
best_name = ""
best_score = -1
for i in range(count):
    name, score = input().split()
    score = int(score)
    total = total + score
    if score > best_score:
        best_score = score
        best_name = name
    print(name, get_grade(score))
print(f"average {total / count:.2f}")
print("best", best_name)
