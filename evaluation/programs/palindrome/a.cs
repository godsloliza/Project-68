using System;

class Program
{
//%%
    static string Lower(string word) {
        string result = "";
        for (int index = 0; index < word.Length; index++) {
            char letter = word[index];
            if (letter >= 'A' && letter <= 'Z') {
                letter = (char) (letter + 32);
            }
            result += letter;
        }
        return result;
    }

//%%
    static bool SameBothWays(string word) {
        int size = word.Length;
        for (int place = 0; place < size / 2; place++) {
            if (word[place] != word[size - 1 - place]) {
                return false;
            }
        }
        return true;
    }

//%%
    static void Main() {
        int amount = int.Parse(Console.ReadLine());
        //@ int total = Check(amount); | static int Check(int amount) { | return total; }
        int total = 0;
        for (int number = 0; number < amount; number++) {
            string word = Console.ReadLine().Trim();
            if (SameBothWays(Lower(word))) {
                Console.WriteLine(word + " yes");
                total++;
            } else {
                Console.WriteLine(word + " no");
            }
        }
        //@@
        Console.WriteLine("total " + total);
    }
}
