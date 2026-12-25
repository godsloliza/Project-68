import java.util.Arrays;
import java.util.Scanner;

public class Main {
    static class Word implements Comparable<Word> {
        String text;
        int times;

        Word(String text) {
            this.text = text;
        }

        @Override
        public int compareTo(Word other) {
            if (times != other.times) return Integer.compare(other.times, times);
            return text.compareTo(other.text);
        }
    }

    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        String[] all = new String[sc.nextInt()];
        for (int i = 0; i < all.length; i++) all[i] = sc.next();
        Arrays.sort(all);
        Word[] found = new Word[all.length];
        int kinds = 0;
        String previous = "";
        for (String text : all) {
            if (!text.equals(previous)) found[kinds++] = new Word(text);
            found[kinds - 1].times++;
            previous = text;
        }
        Arrays.sort(found, 0, kinds);
        int i = 0;
        while (i < kinds) {
            System.out.printf("%s %d%n", found[i].text, found[i].times);
            i++;
        }
        System.out.printf("different %d%n", kinds);
    }
}
