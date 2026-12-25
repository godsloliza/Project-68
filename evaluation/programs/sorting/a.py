import sys


#%%
def sort(values):
    size = len(values)
    for start in range(size - 1):
        smallest = start
        for place in range(start + 1, size):
            if values[place] < values[smallest]:
                smallest = place
        kept = values[start]
        values[start] = values[smallest]
        values[smallest] = kept


#%%
def median(values):
    middle = len(values) // 2
    if len(values) % 2 == 1:
        return float(values[middle])
    return (values[middle - 1] + values[middle]) / 2


#%%
def main():
    words = sys.stdin.read().split()
    values = []
    for index in range(int(words[0])):
        values.append(int(words[index + 1]))
    sort(values)
    print(" ".join(map(str, values)))
    print("median {:.1f}".format(median(values)))
    #@ unique = count_unique(values) | def count_unique(values): | return unique
    unique = 1
    for spot in range(1, len(values)):
        if values[spot] != values[spot - 1]:
            unique += 1
    #@@
    print("unique", unique)


main()
