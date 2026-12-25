import java.util.Scanner;

public class Main {
//%%
    static void showTurned(int[][] table, int rows, int columns) {
        for (int column = 0; column < columns; column++) {
            for (int row = 0; row < rows; row++) {
                System.out.print(table[row][column] + " ");
            }
            System.out.println();
        }
    }

//%%
    static int largest(int[][] table, int rows, int columns) {
        int best = table[0][0];
        for (int line = 0; line < rows; line++) {
            for (int spot = 0; spot < columns; spot++) {
                if (table[line][spot] > best) {
                    best = table[line][spot];
                }
            }
        }
        return best;
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int rows = input.nextInt();
        int columns = input.nextInt();
        int[][] table = new int[rows][columns];
        for (int index = 0; index < rows; index++) {
            for (int item = 0; item < columns; item++) {
                table[index][item] = input.nextInt();
            }
        }
        showTurned(table, rows, columns);
        System.out.print("sums");
        //@ addRows(table, rows, columns); | static void addRows(int[][] table, int rows, int columns) { | }
        for (int place = 0; place < rows; place++) {
            int total = 0;
            for (int cell = 0; cell < columns; cell++) {
                total += table[place][cell];
            }
            System.out.print(" " + total);
        }
        //@@
        System.out.println();
        System.out.println("max " + largest(table, rows, columns));
    }
}
