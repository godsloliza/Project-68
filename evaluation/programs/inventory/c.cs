using System;
using System.Collections.Generic;

class Item
{
    public string Name;
    public int Amount;
}

class Shop
{
    private List<Item> items = new List<Item>();

    public Item Find(string name)
    {
        Item item = items.Find(i => i.Name == name);
        if (item == null)
        {
            item = new Item { Name = name };
            items.Add(item);
        }
        return item;
    }

    public void Take(string name, int amount)
    {
        Item item = Find(name);
        if (item.Amount < amount) throw new InvalidOperationException("not enough");
        item.Amount -= amount;
    }

    public int Kinds()
    {
        int kinds = 0;
        foreach (Item item in items) kinds += item.Amount > 0 ? 1 : 0;
        return kinds;
    }
}

class Program
{
    static void Execute(Shop shop, string[] words)
    {
        try
        {
            if (words[0] == "show")
            {
                Item item = shop.Find(words[1]);
                Console.WriteLine("{0} {1}", item.Name, item.Amount);
                return;
            }
            int amount = Convert.ToInt32(words[2]);
            if (words[0] == "add")
            {
                shop.Find(words[1]).Amount += amount;
                return;
            }
            shop.Take(words[1], amount);
            Console.WriteLine("ok");
        }
        catch (InvalidOperationException e)
        {
            Console.WriteLine(e.Message);
        }
    }

    static void Main()
    {
        Shop shop = new Shop();
        int left = Convert.ToInt32(Console.ReadLine());
        while (left-- > 0) Execute(shop, Console.ReadLine().Split(' '));
        Console.WriteLine("items " + shop.Kinds());
    }
}
