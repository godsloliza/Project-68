import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int n = in.nextInt(), hits = 0;
        while (n-- > 0) {
            String w = in.next();
            boolean good = new StringBuilder(w).reverse().toString().equalsIgnoreCase(w);
            if (good) hits++;
            System.out.println(w + (good ? " yes" : " no"));
        }
        System.out.println("total " + hits);
    }
}
