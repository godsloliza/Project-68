using System;
using System.Text;

class Program
{
    static void Main()
    {
        int[] range = Array.ConvertAll(Console.ReadLine().Split(), int.Parse);
        bool[] composite = new bool[range[1] + 1];
        int count = 0;
        var text = new StringBuilder();
        for (int i = 2; i <= range[1]; i++)
        {
            if (composite[i]) continue;
            for (long j = (long)i * i; j <= range[1]; j += i) composite[j] = true;
            if (i < range[0]) continue;
            text.Append(i).Append(' ');
            count++;
        }
        Console.WriteLine(count == 0 ? "none" : text.ToString().TrimEnd());
        Console.WriteLine($"count {count}");
    }
}
