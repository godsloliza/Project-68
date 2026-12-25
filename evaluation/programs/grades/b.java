import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Scanner;
import java.util.TreeMap;

public class Main {
    public static void main(String[] args) {
        TreeMap<Integer, Character> limits = new TreeMap<>(Map.of(0, 'F', 50, 'D', 60, 'C', 70, 'B', 80, 'A'));
        Map<String, Integer> people = new LinkedHashMap<>();
        Scanner in = new Scanner(System.in);
        for (int n = in.nextInt(); n > 0; n--) people.put(in.next(), in.nextInt());
        people.forEach((name, score) ->
            System.out.println(name + " " + limits.floorEntry(score).getValue()));
        var numbers = people.values().stream().mapToInt(Integer::intValue).summaryStatistics();
        System.out.println(String.format("average %.2f", numbers.getAverage()));
        for (var entry : people.entrySet()) {
            if (entry.getValue() == numbers.getMax()) {
                System.out.println("best " + entry.getKey());
                break;
            }
        }
    }
}
