using System;
using System.Collections.Generic;

class Program
{
    static List<string> names = new List<string>();
    static Dictionary<string, int> balances = new Dictionary<string, int>();

//%%
    static void OpenAccount(string name) {
        if (balances.ContainsKey(name)) {
            Console.WriteLine("error");
        } else {
            names.Add(name);
            balances[name] = 0;
        }
    }

//%%
    static void Deposit(string name, int amount) {
        if (!balances.ContainsKey(name)) {
            Console.WriteLine("error");
        } else {
            balances[name] += amount;
        }
    }

//%%
    static void Withdraw(string name, int amount) {
        if (!balances.ContainsKey(name) || balances[name] < amount) {
            Console.WriteLine("error");
        } else {
            balances[name] -= amount;
        }
    }

//%%
    static void MoveMoney(string source, string target, int amount) {
        if (!balances.ContainsKey(source) || !balances.ContainsKey(target)) {
            Console.WriteLine("error");
        } else if (balances[source] < amount) {
            Console.WriteLine("error");
        } else {
            balances[source] -= amount;
            balances[target] += amount;
        }
    }

//%%
    static void Main() {
        int commands = int.Parse(Console.ReadLine());
        for (int number = 0; number < commands; number++) {
            string[] parts = Console.ReadLine().Split();
            if (parts[0] == "open") {
                OpenAccount(parts[1]);
            } else if (parts[0] == "deposit") {
                Deposit(parts[1], int.Parse(parts[2]));
            } else if (parts[0] == "withdraw") {
                Withdraw(parts[1], int.Parse(parts[2]));
            } else {
                MoveMoney(parts[1], parts[2], int.Parse(parts[3]));
            }
        }
        //@ int total = Summary(); | static int Summary() { | return total; }
        int total = 0;
        for (int row = 0; row < names.Count; row++) {
            Console.WriteLine(names[row] + " " + balances[names[row]]);
            total += balances[names[row]];
        }
        //@@
        Console.WriteLine("total " + total);
    }
}
