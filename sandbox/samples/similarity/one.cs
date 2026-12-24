using System;

class Program
{
/*%%*/
    static int[] ReadScores()
    {
        int count = int.Parse(Console.ReadLine());
        int[] scores = new int[count];
        for (int i = 0; i < count; i++)
        {
            scores[i] = int.Parse(Console.ReadLine());
        }
        return scores;
    }
/*%%*/
    static double Average(int[] scores)
    {
        int total = 0;
        foreach (int score in scores)
        {
            total += score;
        }
        if (scores.Length == 0)
        {
            return 0;
        }
        return (double)total / scores.Length;
    }
/*%%*/
    static int[] Histogram(int[] scores)
    {
        int[] groups = new int[5];
        foreach (int score in scores)
        {
            int place = score / 20;
            if (place > 4)
            {
                place = 4;
            }
            groups[place]++;
        }
        return groups;
    }
/*%%*/
    static void Main()
    {
        int[] scores = ReadScores();
        if (scores.Length == 0)
        {
            Console.WriteLine("empty");
            return;
        }
        Console.WriteLine("average " + Average(scores).ToString("F2"));
        int highest = scores[0];
        foreach (int score in scores)
        {
            if (score > highest)
            {
                highest = score;
            }
        }
        Console.WriteLine("highest " + highest);
        int[] groups = Histogram(scores);
        for (int place = 0; place < groups.Length; place++)
        {
            Console.WriteLine(place * 20 + " " + new string('*', groups[place]));
        }
    }
/*%%*/
}
