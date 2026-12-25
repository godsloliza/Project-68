import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.StringTokenizer;

public class Main {
    static final String[] ids = new String[500];
    static final int[] cash = new int[500];
    static int people;

    static int who(String id) {
        for (int i = people - 1; i >= 0; i--) if (ids[i].equals(id)) return i;
        return -1;
    }

    static boolean step(StringTokenizer t) {
        char verb = t.nextToken().charAt(0);
        String id = t.nextToken();
        int x = who(id);
        if (verb == 'o') {
            if (x != -1) return false;
            ids[people++] = id;
            return true;
        }
        int y = verb == 'm' ? who(t.nextToken()) : x;
        int amount = Integer.parseInt(t.nextToken());
        if (x < 0 || y < 0) return false;
        if (verb != 'd') {
            if (cash[x] < amount) return false;
            cash[x] -= amount;
        }
        if (verb != 'w') cash[y] += amount;
        return true;
    }

    public static void main(String[] args) throws IOException {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        int n = Integer.parseInt(in.readLine().trim()), sum = 0;
        for (; n > 0; n--) {
            if (!step(new StringTokenizer(in.readLine()))) System.out.println("error");
        }
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < people; sum += cash[i++]) out.append(ids[i] + " " + cash[i] + "\n");
        System.out.println(out + "total " + sum);
    }
}
