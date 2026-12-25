number = int(input())
score_list = {}
round_number = 0
while round_number < number:
    text = input()
    space = text.find(" ")
    score_list[text[:space]] = int(text[space + 1:])
    round_number = round_number + 1
total = 0
highest = 0
top_name = ""
for name in score_list:
    score = score_list[name]
    if score >= 80:
        print(name + " A")
    elif score >= 70:
        print(name + " B")
    elif score >= 60:
        print(name + " C")
    elif score >= 50:
        print(name + " D")
    else:
        print(name + " F")
    total = total + score
    if score > highest:
        highest = score
        top_name = name
print("average {:.2f}".format(total / number))
print("best " + top_name)
