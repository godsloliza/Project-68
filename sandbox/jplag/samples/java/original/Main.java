import java.util.Scanner;

public class Main {
    static double average(int[] scores, int count) {
        int total = 0;
        for (int i = 0; i < count; i++) {
            total += scores[i];
        }
        return count == 0 ? 0 : (double) total / count;
    }

    static int highest(int[] scores, int count) {
        int best = scores[0];
        for (int i = 1; i < count; i++) {
            if (scores[i] > best) {
                best = scores[i];
            }
        }
        return best;
    }

    static void sort(int[] scores, int count) {
        for (int i = 0; i < count - 1; i++) {
            for (int j = 0; j < count - 1 - i; j++) {
                if (scores[j] > scores[j + 1]) {
                    int temp = scores[j];
                    scores[j] = scores[j + 1];
                    scores[j + 1] = temp;
                }
            }
        }
    }

    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int count = input.nextInt();
        int[] scores = new int[count];
        for (int i = 0; i < count; i++) {
            scores[i] = input.nextInt();
        }
        sort(scores, count);
        for (int i = 0; i < count; i++) {
            System.out.print(scores[i] + " ");
        }
        System.out.println();
        System.out.println(average(scores, count));
        System.out.println(highest(scores, count));
    }
}
