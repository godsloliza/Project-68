using System;
using System.Linq;

int n = int.Parse(Console.ReadLine());
var people = Enumerable.Range(0, n)
    .Select(_ => Console.ReadLine().Split())
    .Select(p => (Name: p[0], Score: int.Parse(p[1])))
    .ToList();
foreach (var (name, score) in people)
{
    string grade = score switch { >= 80 => "A", >= 70 => "B", >= 60 => "C", >= 50 => "D", _ => "F" };
    Console.WriteLine($"{name} {grade}");
}
Console.WriteLine($"average {people.Average(p => p.Score):F2}");
Console.WriteLine($"best {people.MaxBy(p => p.Score).Name}");
