count = int(input())
ordered = []
different = 0
for text in input().split():
    value = int(text)
    if value not in ordered:
        different += 1
    position = len(ordered)
    while position > 0 and ordered[position - 1] > value:
        position -= 1
    ordered.insert(position, value)
output = ""
for value in ordered:
    output += f"{value} "
print(output.strip())
if count % 2:
    print(f"median {ordered[count // 2]}.0")
else:
    pair = ordered[count // 2 - 1:count // 2 + 1]
    print("median %.1f" % (sum(pair) / 2))
print(f"unique {different}")
