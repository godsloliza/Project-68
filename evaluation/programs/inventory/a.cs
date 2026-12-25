using System;
using System.Collections.Generic;

class Program
{
    static Dictionary<string, int> stock = new Dictionary<string, int>();

//%%
    static void AddItem(string name, int amount) {
        if (stock.ContainsKey(name)) {
            stock[name] += amount;
        } else {
            stock[name] = amount;
        }
    }

//%%
    static void SellItem(string name, int amount) {
        if (!stock.ContainsKey(name) || stock[name] < amount) {
            Console.WriteLine("not enough");
        } else {
            stock[name] -= amount;
            Console.WriteLine("ok");
        }
    }

//%%
    static void ShowItem(string name) {
        int amount = 0;
        if (stock.ContainsKey(name)) {
            amount = stock[name];
        }
        Console.WriteLine(name + " " + amount);
    }

//%%
    static void Main() {
        int commands = int.Parse(Console.ReadLine());
        for (int number = 0; number < commands; number++) {
            string[] parts = Console.ReadLine().Split();
            if (parts[0] == "show") {
                ShowItem(parts[1]);
            } else {
                int amount = int.Parse(parts[2]);
                if (parts[0] == "add") {
                    AddItem(parts[1], amount);
                } else {
                    SellItem(parts[1], amount);
                }
            }
        }
        //@ int left = CountLeft(); | static int CountLeft() { | return left; }
        int left = 0;
        foreach (string item in stock.Keys) {
            if (stock[item] > 0) {
                left++;
            }
        }
        //@@
        Console.WriteLine("items " + left);
    }
}
