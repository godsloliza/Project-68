import java.util.Scanner;

public class Main {
//%%
    static String letter(int score) {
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
    static int bestIndex(int[] scores) {
        int best = 0;
        for (int place = 1; place < scores.length; place++) {
            if (scores[place] > scores[best]) {
                best = place;
            }
        }
        return best;
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int amount = input.nextInt();
        String[] names = new String[amount];
        int[] scores = new int[amount];
        for (int index = 0; index < amount; index++) {
            names[index] = input.next();
            scores[index] = input.nextInt();
        }
        //@ int total = report(names, scores, amount); | static int report(String[] names, int[] scores, int amount) { | return total; }
        int total = 0;
        for (int row = 0; row < amount; row++) {
            System.out.println(names[row] + " " + letter(scores[row]));
            total += scores[row];
        }
        //@@
        System.out.printf("average %.2f\n", (double) total / amount);
        System.out.println("best " + names[bestIndex(scores)]);
    }
}
