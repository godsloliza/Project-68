using System;
using System.Collections.Generic;

class Word : IComparable<Word>
{
    public string Text;
    public int Times;

    public int CompareTo(Word other)
    {
        int order = other.Times.CompareTo(Times);
        return order != 0 ? order : string.CompareOrdinal(Text, other.Text);
    }
}

class Program
{
    static void Main()
    {
        int n = Convert.ToInt32(Console.ReadLine());
        var table = new Dictionary<string, Word>();
        foreach (string text in Console.ReadLine().Trim().Split(' '))
        {
            if (table.TryGetValue(text, out Word word)) word.Times++;
            else table.Add(text, new Word { Text = text, Times = 1 });
        }
        var order = new List<Word>(table.Values);
        order.Sort();
        foreach (Word word in order) Console.WriteLine("{0} {1}", word.Text, word.Times);
        Console.WriteLine("different {0}", order.Count);
    }
}
