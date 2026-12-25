using System;
using System.Linq;

int n = int.Parse(Console.ReadLine());
int[] v = Console.ReadLine().Split().Select(int.Parse).OrderBy(x => x).ToArray();
Console.WriteLine(string.Join(' ', v));
Console.WriteLine($"median {(v[n / 2] + v[(n - 1) / 2]) / 2.0:F1}");
Console.WriteLine($"unique {v.Distinct().Count()}");
