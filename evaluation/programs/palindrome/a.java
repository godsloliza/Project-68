import java.util.Scanner;

public class Main {
//%%
    static String lower(String word) {
        String result = "";
        for (int index = 0; index < word.length(); index++) {
            char letter = word.charAt(index);
            if (letter >= 'A' && letter <= 'Z') {
                letter = (char) (letter + 32);
            }
            result += letter;
        }
        return result;
    }

//%%
    static boolean sameBothWays(String word) {
        int size = word.length();
        for (int place = 0; place < size / 2; place++) {
            if (word.charAt(place) != word.charAt(size - 1 - place)) {
                return false;
            }
        }
        return true;
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int amount = input.nextInt();
        //@ int total = check(input, amount); | static int check(Scanner input, int amount) { | return total; }
        int total = 0;
        for (int number = 0; number < amount; number++) {
            String word = input.next();
            if (sameBothWays(lower(word))) {
                System.out.println(word + " yes");
                total++;
            } else {
                System.out.println(word + " no");
            }
        }
        //@@
        System.out.println("total " + total);
    }
}
