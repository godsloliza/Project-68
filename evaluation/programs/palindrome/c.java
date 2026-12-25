import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Scanner;

public class Main {
    static String test(String text) {
        Deque<Character> letters = new ArrayDeque<>();
        for (char c : text.toUpperCase().toCharArray()) letters.addLast(c);
        while (letters.size() > 1) {
            if (!letters.pollFirst().equals(letters.pollLast())) return "no";
        }
        return "yes";
    }

    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        String[] answers = new String[Integer.parseInt(sc.next())];
        int found = 0;
        for (int i = 0; i < answers.length; i++) {
            String text = sc.next();
            String answer = test(text);
            answers[i] = text + " " + answer;
            found += answer.length() / 3;
        }
        System.out.println(String.join("\n", answers));
        System.out.println("total " + found);
    }
}
