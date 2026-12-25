using System;
using System.Collections.Generic;

class Program
{
    delegate void Command(string item, int amount);

    static void Main()
    {
        var goods = new Dictionary<string, int>();
        int filled = 0;

        void Change(string item, int by)
        {
            int before = goods.GetValueOrDefault(item);
            goods[item] = before + by;
            filled += Math.Sign(before + by) - Math.Sign(before);
        }

        var commands = new Dictionary<string, Command>
        {
            ["add"] = Change,
            ["show"] = (item, _) => Console.WriteLine(item + " " + goods.GetValueOrDefault(item)),
            ["sell"] = (item, amount) =>
            {
                bool possible = goods.GetValueOrDefault(item) >= amount;
                if (possible) Change(item, -amount);
                Console.WriteLine(possible ? "ok" : "not enough");
            },
        };
        int n = int.Parse(Console.ReadLine());
        for (int i = 1; i <= n; i++)
        {
            string[] p = Console.ReadLine().Split(' ');
            commands[p[0]](p[1], p.Length > 2 ? int.Parse(p[2]) : 0);
        }
        Console.WriteLine("items " + filled);
    }
}
