class Matrix:
    def __init__(self, r, c):
        self.r, self.c = r, c
        self.cells = {}

    def fill(self):
        for i in range(self.r):
            for j, v in enumerate(input().split()):
                self.cells[i, j] = int(v)

    def turned(self):
        other = Matrix(self.c, self.r)
        for (i, j), v in self.cells.items():
            other.cells[j, i] = v
        return other

    def row(self, i):
        return [self.cells[i, j] for j in range(self.c)]


r, c = map(int, input().split())
m = Matrix(r, c)
m.fill()
t = m.turned()
i = 0
while i < c:
    print(" ".join(str(v) for v in t.row(i)))
    i += 1
print("sums " + " ".join(str(sum(m.row(i))) for i in range(r)))
print("max " + str(max(m.cells.values())))
