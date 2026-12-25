import java.util.Scanner;
import java.util.TreeMap;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        var shelf = new TreeMap<String, Integer>();
        int n = Integer.parseInt(in.nextLine().trim());
        for (int i = 0; i < n; i++) {
            String[] w = in.nextLine().trim().split(" ");
            int have = shelf.getOrDefault(w[1], 0);
            switch (w[0]) {
                case "add" -> shelf.merge(w[1], Integer.parseInt(w[2]), Integer::sum);
                case "show" -> System.out.println(w[1] + " " + have);
                case "sell" -> {
                    int rest = have - Integer.parseInt(w[2]);
                    if (rest >= 0) shelf.put(w[1], rest);
                    System.out.println(rest < 0 ? "not enough" : "ok");
                }
            }
        }
        shelf.values().removeIf(v -> v == 0);
        System.out.println("items " + shelf.size());
    }
}
