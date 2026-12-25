using System;

class Program
{
    static bool Mirrored(ReadOnlySpan<char> s)
    {
        if (s.Length < 2) return true;
        if (char.ToLower(s[0]) != char.ToLower(s[^1])) return false;
        return Mirrored(s[1..^1]);
    }

    static int Next(int left)
    {
        if (left == 0) return 0;
        string word = Console.ReadLine().Trim();
        Console.Write(word);
        int mine = 0;
        if (Mirrored(word))
        {
            Console.WriteLine(" yes");
            mine = 1;
        }
        else Console.WriteLine(" no");
        return mine + Next(left - 1);
    }

    static void Main()
    {
        int found = Next(int.Parse(Console.ReadLine()));
        Console.WriteLine("total {0}", found);
    }
}
