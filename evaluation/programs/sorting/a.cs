using System;

class Program
{
//%%
    static void Sort(int[] values) {
        int size = values.Length;
        for (int start = 0; start < size - 1; start++) {
            int smallest = start;
            for (int place = start + 1; place < size; place++) {
                if (values[place] < values[smallest]) {
                    smallest = place;
                }
            }
            int kept = values[start];
            values[start] = values[smallest];
            values[smallest] = kept;
        }
    }

//%%
    static double Median(int[] values) {
        int middle = values.Length / 2;
        if (values.Length % 2 == 1) {
            return values[middle];
        }
        return (values[middle - 1] + values[middle]) / 2.0;
    }

//%%
    static void Main() {
        int size = int.Parse(Console.ReadLine());
        string[] parts = Console.ReadLine().Split();
        int[] values = new int[size];
        for (int index = 0; index < size; index++) {
            values[index] = int.Parse(parts[index]);
        }
        Sort(values);
        for (int item = 0; item < size; item++) {
            Console.Write(values[item] + " ");
        }
        Console.WriteLine();
        Console.WriteLine("median " + Median(values).ToString("F1"));
        //@ int unique = CountUnique(values, size); | static int CountUnique(int[] values, int size) { | return unique; }
        int unique = 1;
        for (int spot = 1; spot < size; spot++) {
            if (values[spot] != values[spot - 1]) {
                unique++;
            }
        }
        //@@
        Console.WriteLine("unique " + unique);
    }
}
