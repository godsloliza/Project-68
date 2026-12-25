n = int(input())
top = -1
winner = ""
summed = 0
i = 0
while i < n:
    who, text = input().split()
    mark = int(text)
    summed = summed + mark
    if mark > top:
        top, winner = mark, who
    if mark < 50:
        g = "F"
    elif mark < 60:
        g = "D"
    elif mark < 70:
        g = "C"
    elif mark < 80:
        g = "B"
    else:
        g = "A"
    print(who + " " + g)
    i += 1
print("average", format(summed / n, ".2f"))
print("best", winner)
