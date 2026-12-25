using System;
using System.Collections.Generic;

class Program
{
//%%
    static bool IsPrime(int number) {
        if (number < 2) {
            return false;
        }
        for (int divisor = 2; divisor * divisor <= number; divisor++) {
            if (number % divisor == 0) {
                return false;
            }
        }
        return true;
    }

//%%
    static void Show(List<int> values) {
        if (values.Count == 0) {
            Console.Write("none");
        }
        for (int index = 0; index < values.Count; index++) {
            Console.Write(values[index] + " ");
        }
        Console.WriteLine();
        Console.WriteLine("count " + values.Count);
    }

//%%
    static void Main() {
        string[] parts = Console.ReadLine().Split();
        int low = int.Parse(parts[0]);
        int high = int.Parse(parts[1]);
        //@ List<int> found = Collect(low, high); | static List<int> Collect(int low, int high) { | return found; }
        List<int> found = new List<int>();
        for (int candidate = low; candidate <= high; candidate++) {
            if (IsPrime(candidate)) {
                found.Add(candidate);
            }
        }
        //@@
        Show(found);
    }
}
