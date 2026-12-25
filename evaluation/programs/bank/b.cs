using System;
using System.Collections.Generic;
using System.Linq;

var order = new List<string>();
var money = new Dictionary<string, long>();
int n = int.Parse(Console.ReadLine());
while (n-- > 0)
{
    var w = Console.ReadLine().Split();
    if (w[0] == "open")
    {
        if (money.TryAdd(w[1], 0)) order.Add(w[1]);
        else Console.WriteLine("error");
        continue;
    }
    long amount = long.Parse(w[^1]);
    bool adding = w[0] == "deposit";
    if (w[1..^1].Any(id => !money.ContainsKey(id)) || (!adding && money[w[1]] < amount))
    {
        Console.WriteLine("error");
        continue;
    }
    money[w[1]] += adding ? amount : -amount;
    if (w.Length == 4) money[w[2]] += amount;
}
order.ForEach(id => Console.WriteLine($"{id} {money[id]}"));
Console.WriteLine($"total {money.Values.Sum()}");
