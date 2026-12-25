using System;

class Program
{
    static void Main()
    {
        int n = int.Parse(Console.ReadLine()), i = 0, top = -1;
        string winner = "";
        decimal sum = 0;
        do
        {
            string[] p = Console.ReadLine().Split(' ');
            int mark = int.Parse(p[1]);
            sum += mark;
            char g;
            if (mark < 50) g = 'F';
            else if (mark < 60) g = 'D';
            else if (mark < 70) g = 'C';
            else if (mark < 80) g = 'B';
            else g = 'A';
            Console.WriteLine("{0} {1}", p[0], g);
            if (mark > top)
            {
                top = mark;
                winner = p[0];
            }
        } while (++i < n);
        Console.WriteLine("average " + Math.Round(sum / n, 2).ToString("0.00"));
        Console.WriteLine("best " + winner);
    }
}
