using System;
using System.Linq;

int[] Row() => Console.ReadLine().Split().Select(int.Parse).ToArray();
var size = Row();
var grid = Enumerable.Range(0, size[0]).Select(_ => Row()).ToArray();
for (int c = 0; c < size[1]; c++) Console.WriteLine(string.Join(" ", grid.Select(r => r[c])));
Console.WriteLine("sums " + string.Join(" ", grid.Select(r => r.Sum())));
Console.WriteLine("max " + grid.Max(r => r.Max()));
