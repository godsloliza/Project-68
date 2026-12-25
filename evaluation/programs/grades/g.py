def grade_of(point):
    grade = "F"
    if point >= 50:
        grade = "D"
    if point >= 60:
        grade = "C"
    if point >= 70:
        grade = "B"
    if point >= 80:
        grade = "A"
    return grade


def average_of(points):
    total = 0
    for point in points:
        total += point
    return total / len(points)


students = []
for _ in range(int(input())):
    row = input().split()
    students.append([row[0], int(row[1])])
points = []
for student in students:
    print(student[0], grade_of(student[1]))
    points.append(student[1])
print("average", "{:.2f}".format(average_of(points)))
for student in students:
    if student[1] == max(points):
        print("best", student[0])
        break
