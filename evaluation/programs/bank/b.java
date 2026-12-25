import java.util.LinkedHashMap;
import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        var money = new LinkedHashMap<String, Long>();
        int n = Integer.parseInt(in.nextLine().trim());
        while (n-- > 0) {
            String[] w = in.nextLine().trim().split(" ");
            if (w[0].equals("open")) {
                if (money.putIfAbsent(w[1], 0L) != null) System.out.println("error");
                continue;
            }
            long amount = Long.parseLong(w[w.length - 1]);
            boolean in1 = w[0].equals("deposit"), two = w.length == 4;
            Long have = money.get(w[1]);
            if (have == null || two && !money.containsKey(w[2]) || !in1 && have < amount) {
                System.out.println("error");
                continue;
            }
            money.merge(w[1], in1 ? amount : -amount, Long::sum);
            if (two) money.merge(w[2], amount, Long::sum);
        }
        money.forEach((id, m) -> System.out.println(id + " " + m));
        System.out.println("total " + money.values().stream().mapToLong(m -> m).sum());
    }
}
