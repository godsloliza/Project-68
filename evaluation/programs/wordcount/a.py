import sys


#%%
def count_words(words):
    counts = {}
    for word in words:
        if word in counts:
            counts[word] += 1
        else:
            counts[word] = 1
    return counts


#%%
def comes_first(one, two, counts):
    if counts[one] != counts[two]:
        return counts[one] > counts[two]
    return one < two


#%%
def main():
    words = sys.stdin.read().split()
    counts = count_words(words[1:int(words[0]) + 1])
    order = list(counts)
    #@ arrange(order, counts) | def arrange(order, counts): |
    for end in range(len(order) - 1, 0, -1):
        for place in range(end):
            if comes_first(order[place + 1], order[place], counts):
                kept = order[place]
                order[place] = order[place + 1]
                order[place + 1] = kept
    #@@
    for word in order:
        print(word, counts[word])
    print("different", len(order))


main()
