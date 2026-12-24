import java.util.Scanner;

public class Main {
    static double calcMean(int[] points, int howMany) {
        int acc = 0;
        for (int a = 0; a < howMany; a++) {
            acc += points[a];
        }
        return howMany == 0 ? 0 : (double) acc / howMany;
    }

    static int findTop(int[] points, int howMany) {
        int peak = points[0];
        for (int a = 1; a < howMany; a++) {
            if (points[a] > peak) {
                peak = points[a];
            }
        }
        return peak;
    }

    static void arrange(int[] points, int howMany) {
        for (int a = 0; a < howMany - 1; a++) {
            for (int b = 0; b < howMany - 1 - a; b++) {
                if (points[b] > points[b + 1]) {
                    int swapBox = points[b];
                    points[b] = points[b + 1];
                    points[b + 1] = swapBox;
                }
            }
        }
    }

    public static void main(String[] args) {
        Scanner reader = new Scanner(System.in);
        int howMany = reader.nextInt();
        int[] points = new int[howMany];
        for (int a = 0; a < howMany; a++) {
            points[a] = reader.nextInt();
        }
        arrange(points, howMany);
        for (int a = 0; a < howMany; a++) {
            System.out.print(points[a] + " ");
        }
        System.out.println();
        System.out.println(calcMean(points, howMany));
        System.out.println(findTop(points, howMany));
    }
}
