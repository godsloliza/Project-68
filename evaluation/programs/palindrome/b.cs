using System;
using System.Linq;

class Program
{
    static void Main()
    {
        int n = int.Parse(Console.ReadLine()), hits = 0;
        while (n-- > 0)
        {
            string w = Console.ReadLine().Trim();
            string s = w.ToLower();
            bool good = s.SequenceEqual(s.Reverse());
            if (good) hits++;
            Console.WriteLine($"{w} {(good ? "yes" : "no")}");
        }
        Console.WriteLine($"total {hits}");
    }
}
