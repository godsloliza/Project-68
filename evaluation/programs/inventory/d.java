import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;

public class Main {
    static String[] names = new String[16];
    static int[] left = new int[16];
    static int used = 0;

    static int spot(String name) {
        int i = 0;
        while (i < used && !names[i].equals(name)) i++;
        if (i == used) {
            if (used == names.length) {
                names = java.util.Arrays.copyOf(names, used * 2);
                left = java.util.Arrays.copyOf(left, used * 2);
            }
            names[used++] = name;
        }
        return i;
    }

    public static void main(String[] args) throws IOException {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        int lines = Integer.parseInt(in.readLine());
        do {
            String line = in.readLine();
            int a = line.indexOf(' '), b = line.indexOf(' ', a + 1);
            String name = b < 0 ? line.substring(a + 1) : line.substring(a + 1, b);
            int where = spot(name);
            if (b < 0) {
                System.out.println(name + " " + left[where]);
                continue;
            }
            int amount = Integer.parseInt(line.substring(b + 1));
            boolean selling = line.charAt(0) == 's';
            if (selling && left[where] < amount) {
                System.out.println("not enough");
                continue;
            }
            left[where] += selling ? -amount : amount;
            if (selling) System.out.println("ok");
        } while (--lines > 0);
        int kinds = 0;
        for (int amount : left) kinds += amount > 0 ? 1 : 0;
        System.out.println("items " + kinds);
    }
}
