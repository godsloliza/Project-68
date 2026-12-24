import sys
#%%
def read_scores():
    count = int(input())
    scores = []
    for _ in range(count):
        scores.append(int(input()))
    return scores
#%%
def average(scores):
    total = 0
    for score in scores:
        total += score
    if len(scores) == 0:
        return 0
    return total / len(scores)
#%%
def histogram(scores):
    groups = [0] * 5
    for score in scores:
        place = score // 20
        if place > 4:
            place = 4
        groups[place] += 1
    return groups
#%%
def main():
    scores = read_scores()
    if not scores:
        print("empty")
        sys.exit(0)
    print("average", round(average(scores), 2))
    highest = scores[0]
    for score in scores:
        if score > highest:
            highest = score
    print("highest", highest)
    for place, amount in enumerate(histogram(scores)):
        print(place * 20, "*" * amount)
#%%
main()
