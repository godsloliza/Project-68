using System;
using System.Text;

class Report
{
    private long sum;
    private int size;
    private int best;
    private readonly StringBuilder[] bars = new StringBuilder[5];

    public Report()
    {
        for (int i = 0; i < 5; i++) bars[i] = new StringBuilder(i * 20 + " ");
    }

    public void Add(int value)
    {
        sum += value;
        size++;
        best = Math.Max(best, value);
        bars[value >= 80 ? 4 : value / 20].Append('*');
    }

    public override string ToString()
    {
        if (size == 0) return "empty";
        string head = string.Format("average {0:F2}\nhighest {1}\n", (double)sum / size, best);
        return head + string.Join("\n", (object[])bars);
    }
}

class Program
{
    static void Main()
    {
        Report report = new Report();
        int left = int.Parse(Console.ReadLine());
        while (left-- > 0) report.Add(int.Parse(Console.ReadLine()));
        Console.WriteLine(report);
    }
}
