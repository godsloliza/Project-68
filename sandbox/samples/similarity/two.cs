using System;
using System.Collections.Generic;
using System.Linq;

class Program
{
    static void Main()
    {
        int n = int.Parse(Console.ReadLine());
        List<int> data = Enumerable.Range(0, n).Select(i => int.Parse(Console.ReadLine())).ToList();
        if (!data.Any())
        {
            Console.WriteLine("empty");
            return;
        }
        Console.WriteLine("average " + data.Average().ToString("F2"));
        Console.WriteLine("highest " + data.Max());
        ILookup<int, int> bins = data.ToLookup(x => Math.Min(x / 20, 4));
        for (int b = 0; b < 5; b++)
            Console.WriteLine(b * 20 + " " + new string('*', bins[b].Count()));
    }
}
