using System;
using System.Collections.Generic;

class Program
{
    static void Main()
    {
        int n = int.Parse(Console.ReadLine());
        var times = new SortedDictionary<int, int>();
        foreach (string part in Console.ReadLine().Split(' '))
        {
            int x = int.Parse(part);
            if (!times.ContainsKey(x)) times[x] = 0;
            times[x]++;
        }
        var ordered = new List<int>(n);
        foreach (KeyValuePair<int, int> entry in times)
        {
            int left = entry.Value;
            while (left-- > 0) ordered.Add(entry.Key);
        }
        foreach (int x in ordered) Console.Write("{0} ", x);
        double middle = ordered[n / 2];
        if (n % 2 == 0) middle = (middle + ordered[n / 2 - 1]) / 2;
        Console.WriteLine("\nmedian {0:0.0}\nunique {1}", middle, times.Count);
    }
}
