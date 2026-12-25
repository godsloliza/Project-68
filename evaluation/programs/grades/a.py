import sys


#%%
def letter(score):
    if score >= 80:
        return "A"
    if score >= 70:
        return "B"
    if score >= 60:
        return "C"
    if score >= 50:
        return "D"
    return "F"


#%%
def best_index(scores):
    best = 0
    for place in range(1, len(scores)):
        if scores[place] > scores[best]:
            best = place
    return best


#%%
def main():
    words = sys.stdin.read().split()
    amount = int(words[0])
    names = []
    scores = []
    for index in range(amount):
        names.append(words[1 + index * 2])
        scores.append(int(words[2 + index * 2]))
    #@ total = report(names, scores) | def report(names, scores): | return total
    total = 0
    for row in range(len(names)):
        print(names[row], letter(scores[row]))
        total += scores[row]
    #@@
    print("average {:.2f}".format(total / amount))
    print("best", names[best_index(scores)])


main()
