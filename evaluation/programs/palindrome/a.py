import sys


#%%
def lower(word):
    result = ""
    for letter in word:
        if "A" <= letter <= "Z":
            letter = chr(ord(letter) + 32)
        result += letter
    return result


#%%
def same_both_ways(word):
    size = len(word)
    for index in range(size // 2):
        if word[index] != word[size - 1 - index]:
            return False
    return True


#%%
def main():
    words = sys.stdin.read().split()
    amount = int(words[0])
    #@ total = check(words, amount) | def check(words, amount): | return total
    total = 0
    for place in range(1, amount + 1):
        if same_both_ways(lower(words[place])):
            print(words[place], "yes")
            total += 1
        else:
            print(words[place], "no")
    #@@
    print("total", total)


main()
