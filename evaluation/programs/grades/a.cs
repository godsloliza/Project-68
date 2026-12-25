using System;

class Program
{
//%%
    static string Letter(int score) {
        if (score >= 80) {
            return "A";
        }
        if (score >= 70) {
            return "B";
        }
        if (score >= 60) {
            return "C";
        }
        if (score >= 50) {
            return "D";
        }
        return "F";
    }

//%%
    static int BestIndex(int[] scores) {
        int best = 0;
        for (int place = 1; place < scores.Length; place++) {
            if (scores[place] > scores[best]) {
                best = place;
            }
        }
        return best;
    }

//%%
    static void Main() {
        int amount = int.Parse(Console.ReadLine());
        string[] names = new string[amount];
        int[] scores = new int[amount];
        for (int index = 0; index < amount; index++) {
            string[] parts = Console.ReadLine().Split();
            names[index] = parts[0];
            scores[index] = int.Parse(parts[1]);
        }
        //@ int total = Report(names, scores, amount); | static int Report(string[] names, int[] scores, int amount) { | return total; }
        int total = 0;
        for (int row = 0; row < amount; row++) {
            Console.WriteLine(names[row] + " " + Letter(scores[row]));
            total += scores[row];
        }
        //@@
        double average = (double) total / amount;
        Console.WriteLine("average " + average.ToString("F2"));
        Console.WriteLine("best " + names[BestIndex(scores)]);
    }
}
