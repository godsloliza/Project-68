using System;

class Program
{
    static void Main()
    {
        int n = int.Parse(Console.ReadLine()), kinds = 0;
        string[] all = Console.ReadLine().Split(' ');
        Array.Sort(all, string.CompareOrdinal);
        int[] runs = new int[n];
        int most = 0;
        for (int i = 0, start = 0; i < n; i++)
        {
            if (all[i] != all[start]) start = i;
            runs[start]++;
            most = Math.Max(most, runs[start]);
        }
        while (most > 0)
        {
            for (int i = 0; i < n; i++)
            {
                if (runs[i] != most) continue;
                Console.WriteLine(all[i] + " " + most);
                kinds++;
            }
            most--;
        }
        Console.WriteLine("different " + kinds);
    }
}
