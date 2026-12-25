using System;
using System.Collections.Generic;

class Program
{
    static string Test(string text)
    {
        var letters = new Stack<char>(text.ToUpper());
        foreach (char c in text)
            if (letters.Pop() != char.ToUpper(c)) return "no";
        return "yes";
    }

    static void Main()
    {
        string[] words = new string[Convert.ToInt32(Console.ReadLine())];
        for (int i = 0; i < words.Length; i++) words[i] = Console.ReadLine().Trim();
        var answers = new Dictionary<string, int> { ["yes"] = 0, ["no"] = 0 };
        foreach (string word in words)
        {
            string answer = Test(word);
            answers[answer]++;
            Console.WriteLine(word + " " + answer);
        }
        Console.WriteLine("total " + answers["yes"]);
    }
}
