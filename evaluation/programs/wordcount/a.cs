using System;
using System.Collections.Generic;

class Program
{
    static List<string> words = new List<string>();
    static List<int> counts = new List<int>();

//%%
    static int FindWord(string word) {
        for (int index = 0; index < words.Count; index++) {
            if (words[index] == word) {
                return index;
            }
        }
        return -1;
    }

//%%
    static bool ComesFirst(int one, int two) {
        if (counts[one] != counts[two]) {
            return counts[one] > counts[two];
        }
        return string.CompareOrdinal(words[one], words[two]) < 0;
    }

//%%
    static void Exchange(int one, int two) {
        string kept = words[one];
        int number = counts[one];
        words[one] = words[two];
        counts[one] = counts[two];
        words[two] = kept;
        counts[two] = number;
    }

//%%
    static void Main() {
        int amount = int.Parse(Console.ReadLine());
        string[] parts = Console.ReadLine().Split();
        for (int item = 0; item < amount; item++) {
            string word = parts[item];
            int spot = FindWord(word);
            if (spot < 0) {
                words.Add(word);
                counts.Add(1);
            } else {
                counts[spot]++;
            }
        }
        int size = words.Count;
        //@ Arrange(size); | static void Arrange(int size) { | }
        for (int last = size - 1; last > 0; last--) {
            for (int place = 0; place < last; place++) {
                if (ComesFirst(place + 1, place)) {
                    Exchange(place, place + 1);
                }
            }
        }
        //@@
        for (int row = 0; row < size; row++) {
            Console.WriteLine(words[row] + " " + counts[row]);
        }
        Console.WriteLine("different " + size);
    }
}
