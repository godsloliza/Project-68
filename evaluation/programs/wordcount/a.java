import java.util.ArrayList;
import java.util.List;
import java.util.Scanner;

public class Main {
    static List<String> words = new ArrayList<>();
    static List<Integer> counts = new ArrayList<>();

//%%
    static int findWord(String word) {
        for (int index = 0; index < words.size(); index++) {
            if (words.get(index).equals(word)) {
                return index;
            }
        }
        return -1;
    }

//%%
    static boolean comesFirst(int one, int two) {
        int first = counts.get(one);
        int second = counts.get(two);
        if (first != second) {
            return first > second;
        }
        return words.get(one).compareTo(words.get(two)) < 0;
    }

//%%
    static void exchange(int one, int two) {
        String kept = words.get(one);
        int number = counts.get(one);
        words.set(one, words.get(two));
        counts.set(one, counts.get(two));
        words.set(two, kept);
        counts.set(two, number);
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int amount = input.nextInt();
        for (int item = 0; item < amount; item++) {
            String word = input.next();
            int spot = findWord(word);
            if (spot < 0) {
                words.add(word);
                counts.add(1);
            } else {
                counts.set(spot, counts.get(spot) + 1);
            }
        }
        int size = words.size();
        //@ arrange(size); | static void arrange(int size) { | }
        for (int last = size - 1; last > 0; last--) {
            for (int place = 0; place < last; place++) {
                if (comesFirst(place + 1, place)) {
                    exchange(place, place + 1);
                }
            }
        }
        //@@
        for (int row = 0; row < size; row++) {
            System.out.println(words.get(row) + " " + counts.get(row));
        }
        System.out.println("different " + size);
    }
}
