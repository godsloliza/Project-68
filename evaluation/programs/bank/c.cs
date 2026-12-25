using System;
using System.Collections.Generic;

class BankException : Exception { }

class Account
{
    public string Id { get; private set; }
    public int Balance { get; private set; }

    public Account(string id)
    {
        Id = id;
    }

    public void Change(int by)
    {
        if (Balance + by < 0) throw new BankException();
        Balance += by;
    }
}

class Bank
{
    private readonly List<Account> accounts = new List<Account>();

    private Account Search(string id)
    {
        foreach (Account account in accounts)
        {
            if (account.Id == id) return account;
        }
        return null;
    }

    public Account Get(string id) => Search(id) ?? throw new BankException();

    public void Open(string id)
    {
        if (Search(id) != null) throw new BankException();
        accounts.Add(new Account(id));
    }

    public void Transfer(string from, string to, int amount)
    {
        Account target = Get(to);
        Get(from).Change(-amount);
        target.Change(amount);
    }

    public void Print()
    {
        int total = 0;
        foreach (Account account in accounts)
        {
            Console.WriteLine("{0} {1}", account.Id, account.Balance);
            total += account.Balance;
        }
        Console.WriteLine("total {0}", total);
    }
}

class Program
{
    static void Main()
    {
        Bank bank = new Bank();
        int count = Convert.ToInt32(Console.ReadLine());
        for (int i = 0; i < count; i++)
        {
            string[] p = Console.ReadLine().Split(' ');
            try
            {
                switch (p[0])
                {
                    case "open": bank.Open(p[1]); break;
                    case "deposit": bank.Get(p[1]).Change(int.Parse(p[2])); break;
                    case "withdraw": bank.Get(p[1]).Change(-int.Parse(p[2])); break;
                    default: bank.Transfer(p[1], p[2], int.Parse(p[3])); break;
                }
            }
            catch (BankException)
            {
                Console.WriteLine("error");
            }
        }
        bank.Print();
    }
}
