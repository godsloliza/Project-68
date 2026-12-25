using System;
using System.Collections.Generic;

class Program
{
    static void Main()
    {
        string[] size = Console.ReadLine().Split(' ');
        int left = int.Parse(size[0]);
        var lines = new List<string>();
        string sums = "sums";
        int? top = null;
        while (left > 0)
        {
            int running = 0, spot = 0;
            foreach (string part in Console.ReadLine().Split(' '))
            {
                if (lines.Count <= spot) lines.Add(part);
                else lines[spot] += " " + part;
                spot++;
                int value = int.Parse(part);
                running += value;
                if (top is null || value > top) top = value;
            }
            sums += " " + running;
            left--;
        }
        lines.Add(sums);
        lines.Add("max " + top);
        Console.WriteLine(string.Join("\n", lines));
    }
}
