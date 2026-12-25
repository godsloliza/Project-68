using System;
using System.Collections.Generic;
using System.Linq;

var shelf = new SortedDictionary<string, int>();
for (int n = int.Parse(Console.ReadLine()); n > 0; n--)
{
    var w = Console.ReadLine().Split();
    shelf.TryGetValue(w[1], out int have);
    switch (w)
    {
        case ["add", var item, var q]:
            shelf[item] = have + int.Parse(q);
            break;
        case ["show", var item]:
            Console.WriteLine($"{item} {have}");
            break;
        case [_, var item, var q] when have >= int.Parse(q):
            shelf[item] = have - int.Parse(q);
            Console.WriteLine("ok");
            break;
        default:
            Console.WriteLine("not enough");
            break;
    }
}
Console.WriteLine($"items {shelf.Values.Count(v => v > 0)}");
