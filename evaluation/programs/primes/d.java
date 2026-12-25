import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;

public class Main {
    private final int[] known = new int[20000];
    private int size;

    private boolean accept(int n) {
        int i = 0;
        while (i < size && known[i] <= n / known[i]) {
            if (n % known[i++] == 0) return false;
        }
        known[size++] = n;
        return true;
    }

    private void run(String[] limits) {
        int first = Integer.parseInt(limits[0]), last = Integer.parseInt(limits[1]);
        int printed = 0, n = 2;
        while (n <= last) {
            if (accept(n) && n >= first) {
                System.out.print(printed++ == 0 ? "" + n : " " + n);
            }
            n++;
        }
        if (printed == 0) System.out.print("none");
        System.out.print("\ncount " + printed + "\n");
    }

    public static void main(String[] args) throws IOException {
        BufferedReader reader = new BufferedReader(new InputStreamReader(System.in));
        new Main().run(reader.readLine().trim().split(" +"));
    }
}
