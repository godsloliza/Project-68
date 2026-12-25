using System;
using System.Text;

class Matrix
{
    readonly int rows, cols;
    readonly int[] cells;

    public Matrix(int rows, int cols)
    {
        this.rows = rows;
        this.cols = cols;
        cells = new int[rows * cols];
    }

    public int this[int r, int c]
    {
        get => cells[r * cols + c];
        set => cells[r * cols + c] = value;
    }

    public Matrix Turned()
    {
        var t = new Matrix(cols, rows);
        for (int i = 0; i < cells.Length; i++) t[i % cols, i / cols] = cells[i];
        return t;
    }

    public int Sum(int r)
    {
        int s = 0;
        foreach (int v in cells.AsSpan(r * cols, cols)) s += v;
        return s;
    }

    public int Top()
    {
        int[] copy = (int[])cells.Clone();
        Array.Sort(copy);
        return copy[^1];
    }

    public override string ToString()
    {
        var text = new StringBuilder();
        for (int r = 0; r < rows; r++)
        {
            int c = 0;
            while (c < cols) text.Append(this[r, c++]).Append(c == cols ? '\n' : ' ');
        }
        return text.ToString();
    }
}

class Program
{
    static void Main()
    {
        var words = Console.In.ReadToEnd().Split((char[])null, StringSplitOptions.RemoveEmptyEntries);
        int n = int.Parse(words[0]), m = int.Parse(words[1]);
        var matrix = new Matrix(n, m);
        for (int k = 2; k < words.Length; k++) matrix[(k - 2) / m, (k - 2) % m] = int.Parse(words[k]);
        Console.Write(matrix.Turned());
        Console.Write("sums");
        for (int r = 0; r < n; r++) Console.Write(" {0}", matrix.Sum(r));
        Console.WriteLine("\nmax {0}", matrix.Top());
    }
}
