n = int(input())
names = []
scores = []
for i in range(n):
    data = input().split()
    names.append(data[0])
    scores.append(int(data[1]))
for i in range(n):
    if scores[i] >= 80:
        grade = "A"
    elif scores[i] >= 70:
        grade = "B"
    elif scores[i] >= 60:
        grade = "C"
    elif scores[i] >= 50:
        grade = "D"
    else:
        grade = "F"
    print(names[i], grade)
average = sum(scores) / n
print("average %.2f" % average)
print("best", names[scores.index(max(scores))])
