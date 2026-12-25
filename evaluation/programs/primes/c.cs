using System;
using System.Linq;

var limits = Console.ReadLine().Split().Select(int.Parse).ToArray();
var primes = Enumerable.Range(limits[0], limits[1] - limits[0] + 1)
    .Where(n => n > 1 && Enumerable.Range(2, (int)Math.Sqrt(n) - 1).All(d => n % d != 0))
    .ToList();
Console.WriteLine(primes.Any() ? string.Join(" ", primes) : "none");
Console.WriteLine($"count {primes.Count}");
