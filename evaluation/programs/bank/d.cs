using System;

class Program
{
    static string[] ids = new string[500];
    static int[] cash = new int[500];
    static int people = 0;

    static bool Step(string line)
    {
        string[] p = line.Split(' ');
        int x = Array.IndexOf(ids, p[1], 0, people);
        if (p[0][0] == 'o')
        {
            if (x >= 0) return false;
            ids[people++] = p[1];
            return true;
        }
        if (x < 0) return false;
        int last = p.Length - 1;
        int amount = int.Parse(p[last]);
        int y = last == 3 ? Array.IndexOf(ids, p[2], 0, people) : x;
        if (y < 0) return false;
        if (p[0] != "deposit")
        {
            if (cash[x] < amount) return false;
            cash[x] -= amount;
        }
        if (p[0] != "withdraw") cash[y] += amount;
        return true;
    }

    static void Main()
    {
        int n = int.Parse(Console.ReadLine());
        for (; n > 0; n--)
            if (!Step(Console.ReadLine().Trim())) Console.WriteLine("error");
        int sum = 0, i = 0;
        while (i < people)
        {
            Console.WriteLine($"{ids[i]} {cash[i]}");
            sum += cash[i++];
        }
        Console.WriteLine($"total {sum}");
    }
}
