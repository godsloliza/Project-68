using System;
using System.Collections.Generic;
using System.Linq;

public class Program
{
    public static void Main()
    {
        int n = int.Parse(Console.ReadLine());
        List<int> marks = Enumerable.Range(0, n).Select(_ => int.Parse(Console.ReadLine())).ToList();
        marks.Sort();
        Console.WriteLine(string.Join(" ", marks));
        Console.WriteLine(marks.DefaultIfEmpty(0).Average());
        Console.WriteLine(marks.Last());
    }
}
