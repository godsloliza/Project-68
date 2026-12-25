using System;
using System.Collections.Generic;

class Program
{
    static void Quick(int[] a, int left, int right)
    {
        if (left >= right) return;
        int pivot = a[right], wall = left;
        for (int i = left; i < right; i++)
        {
            if (a[i] >= pivot) continue;
            (a[i], a[wall]) = (a[wall], a[i]);
            wall++;
        }
        (a[right], a[wall]) = (a[wall], a[right]);
        Quick(a, left, wall - 1);
        Quick(a, wall + 1, right);
    }

    static void Main()
    {
        Console.ReadLine();
        int[] data = Array.ConvertAll(Console.ReadLine().Trim().Split(' '), Convert.ToInt32);
        Quick(data, 0, data.Length - 1);
        Console.WriteLine(string.Join(" ", data));
        int half = data.Length / 2;
        float m = data.Length % 2 != 0 ? data[half] : (data[half] + data[half - 1]) * 0.5f;
        Console.WriteLine("median " + m.ToString("0.0"));
        var seen = new HashSet<int>();
        int unique = 0, k = 0;
        while (k < data.Length)
        {
            if (seen.Add(data[k])) unique++;
            k++;
        }
        Console.WriteLine("unique " + unique);
    }
}
