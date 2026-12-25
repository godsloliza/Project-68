import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;

public class Main {
    static class Matrix {
        final int rows, cols;
        final int[] cells;

        Matrix(int rows, int cols) {
            this.rows = rows;
            this.cols = cols;
            cells = new int[rows * cols];
        }

        static Matrix read(BufferedReader in) throws IOException {
            String[] size = in.readLine().trim().split("\\s+");
            Matrix m = new Matrix(Integer.parseInt(size[0]), Integer.parseInt(size[1]));
            for (int r = 0; r < m.rows; r++) {
                String[] parts = in.readLine().trim().split("\\s+");
                for (int c = 0; c < m.cols; c++) m.cells[r * m.cols + c] = Integer.parseInt(parts[c]);
            }
            return m;
        }

        Matrix turned() {
            Matrix t = new Matrix(cols, rows);
            for (int i = 0; i < cells.length; i++) t.cells[i % cols * rows + i / cols] = cells[i];
            return t;
        }

        int sum(int row) {
            int s = 0, c = cols;
            while (c-- > 0) s += cells[row * cols + c];
            return s;
        }

        @Override
        public String toString() {
            var text = new StringBuilder();
            for (int i = 0; i < cells.length; i++)
                text.append(cells[i]).append((i + 1) % cols == 0 ? "\n" : " ");
            return text.toString();
        }
    }

    public static void main(String[] args) throws IOException {
        Matrix m = Matrix.read(new BufferedReader(new InputStreamReader(System.in)));
        System.out.print(m.turned() + "sums");
        for (int r = 0; r < m.rows; r++) System.out.print(" " + m.sum(r));
        int max = m.cells[0];
        for (int v : m.cells) if (v > max) max = v;
        System.out.println("\nmax " + max);
    }
}
