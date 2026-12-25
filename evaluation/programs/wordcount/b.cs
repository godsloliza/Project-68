using System;
using System.Linq;

Console.ReadLine();
var groups = Console.ReadLine().Split()
    .GroupBy(w => w)
    .OrderByDescending(g => g.Count())
    .ThenBy(g => g.Key, StringComparer.Ordinal)
    .ToList();
groups.ForEach(g => Console.WriteLine($"{g.Key} {g.Count()}"));
Console.WriteLine($"different {groups.Count}");
