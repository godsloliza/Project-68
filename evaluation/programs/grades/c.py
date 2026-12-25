class Student:
    def __init__(self, line):
        parts = line.split()
        self.name = parts[0]
        self.score = int(parts[1])

    def grade(self):
        step = self.score // 10
        return "FFFFFDCBAAA"[step]


class Room:
    def __init__(self):
        self.students = []

    def read(self):
        n = int(input())
        while n > 0:
            self.students.append(Student(input()))
            n -= 1

    def average(self):
        return sum(s.score for s in self.students) / len(self.students)

    def best(self):
        order = sorted(self.students, key=lambda s: -s.score)
        return order[0].name


room = Room()
room.read()
for s in room.students:
    print(s.name + " " + s.grade())
print("average %.2f" % room.average())
print("best " + room.best())
