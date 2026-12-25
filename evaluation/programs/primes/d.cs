using System;
using System.Collections.Generic;

class Program
{
    static IEnumerable<int> Primes()
    {
        var known = new List<int>();
        int n = 2;
        while (true)
        {
            bool good = true;
            foreach (int p in known)
            {
                if (p * p > n) break;
                if (n % p == 0)
                {
                    good = false;
                    break;
                }
            }
            if (good)
            {
                known.Add(n);
                yield return n;
            }
            n++;
        }
    }

    static void Main()
    {
        string line = Console.ReadLine();
        int gap = line.IndexOf(' ');
        int from = int.Parse(line.Substring(0, gap)), to = int.Parse(line.Substring(gap + 1));
        int printed = 0;
        foreach (int p in Primes())
        {
            if (p > to) break;
            if (p < from) continue;
            if (printed++ > 0) Console.Write(" ");
            Console.Write(p);
        }
        if (printed == 0) Console.Write("none");
        Console.Write("\ncount {0}\n", printed);
    }
}
