height, width = [int(x) for x in input().split()]
columns = [""] * width
sums = "sums"
top = None
for _ in range(height):
    parts = input().split()
    running = 0
    for spot, part in enumerate(parts):
        columns[spot] += part + " "
        value = int(part)
        running += value
        if top is None or value > top:
            top = value
    sums += " " + str(running)
for text in columns:
    print(text.rstrip())
print(sums)
print("max", top)
