import java.util.Scanner;

public class Main {
/*%%*/
    static int[] readScores(Scanner input) {
        int count = input.nextInt();
        int[] scores = new int[count];
        for (int i = 0; i < count; i++) {
            scores[i] = input.nextInt();
        }
        return scores;
    }
/*%%*/
    static double average(int[] scores) {
        int total = 0;
        for (int score : scores) {
            total += score;
        }
        if (scores.length == 0) {
            return 0;
        }
        return (double) total / scores.length;
    }
/*%%*/
    static int[] histogram(int[] scores) {
        int[] groups = new int[5];
        for (int score : scores) {
            int place = score / 20;
            if (place > 4) {
                place = 4;
            }
            groups[place]++;
        }
        return groups;
    }
/*%%*/
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int[] scores = readScores(input);
        if (scores.length == 0) {
            System.out.println("empty");
            return;
        }
        System.out.printf("average %.2f%n", average(scores));
        int highest = scores[0];
        for (int score : scores) {
            if (score > highest) {
                highest = score;
            }
        }
        System.out.println("highest " + highest);
        int[] groups = histogram(scores);
        for (int place = 0; place < groups.length; place++) {
            System.out.print(place * 20 + " ");
            for (int i = 0; i < groups[place]; i++) {
                System.out.print("*");
            }
            System.out.println();
        }
    }
/*%%*/
}
