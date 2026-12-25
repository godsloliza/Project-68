import java.util.BitSet;
import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int a = in.nextInt(), b = in.nextInt();
        BitSet prime = new BitSet(b + 1);
        prime.set(2, b + 1);
        for (int i = 2; i * i <= b; i = prime.nextSetBit(i + 1))
            for (int j = i * i; j <= b; j += i) prime.clear(j);
        prime.clear(0, a);
        StringBuilder text = new StringBuilder();
        for (int i = prime.nextSetBit(0); i >= 0; i = prime.nextSetBit(i + 1)) text.append(i).append(' ');
        System.out.println(text.isEmpty() ? "none" : text);
        System.out.println("count " + prime.cardinality());
    }
}
