using System;

class Program
{
//%%
    static void ShowTurned(int[,] table, int rows, int columns) {
        for (int column = 0; column < columns; column++) {
            for (int row = 0; row < rows; row++) {
                Console.Write(table[row, column] + " ");
            }
            Console.WriteLine();
        }
    }

//%%
    static int Largest(int[,] table, int rows, int columns) {
        int best = table[0, 0];
        for (int line = 0; line < rows; line++) {
            for (int spot = 0; spot < columns; spot++) {
                if (table[line, spot] > best) {
                    best = table[line, spot];
                }
            }
        }
        return best;
    }

//%%
    static void Main() {
        string[] sizes = Console.ReadLine().Split();
        int rows = int.Parse(sizes[0]);
        int columns = int.Parse(sizes[1]);
        int[,] table = new int[rows, columns];
        for (int index = 0; index < rows; index++) {
            string[] parts = Console.ReadLine().Split();
            for (int item = 0; item < columns; item++) {
                table[index, item] = int.Parse(parts[item]);
            }
        }
        ShowTurned(table, rows, columns);
        Console.Write("sums");
        //@ AddRows(table, rows, columns); | static void AddRows(int[,] table, int rows, int columns) { | }
        for (int place = 0; place < rows; place++) {
            int total = 0;
            for (int cell = 0; cell < columns; cell++) {
                total += table[place, cell];
            }
            Console.Write(" " + total);
        }
        //@@
        Console.WriteLine();
        Console.WriteLine("max " + Largest(table, rows, columns));
    }
}
