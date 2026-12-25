import java.util.Comparator;
import java.util.Map;
import java.util.Scanner;
import java.util.TreeMap;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        Map<String, Integer> counted = new TreeMap<>();
        for (int n = in.nextInt(); n > 0; n--) counted.merge(in.next(), 1, Integer::sum);
        counted.entrySet().stream()
            .sorted(Map.Entry.comparingByValue(Comparator.reverseOrder()))
            .forEach(e -> System.out.println(e.getKey() + " " + e.getValue()));
        System.out.println("different " + counted.size());
    }
}
