import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.stream.IntStream;

public class Main {
    static boolean mirrored(String s, int left, int right) {
        if (left >= right) return true;
        return Character.toLowerCase(s.charAt(left)) == Character.toLowerCase(s.charAt(right))
            && mirrored(s, left + 1, right - 1);
    }

    public static void main(String[] args) throws Exception {
        var reader = new BufferedReader(new InputStreamReader(System.in));
        int n = Integer.parseInt(reader.readLine().strip());
        long total = reader.lines().limit(n).map(String::strip).filter(word -> {
            boolean good = mirrored(word, 0, word.length() - 1);
            System.out.printf("%s %s%n", word, good ? "yes" : "no");
            return good;
        }).count();
        System.out.printf("total %d%n", total);
    }
}
