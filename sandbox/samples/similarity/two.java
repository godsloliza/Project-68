import java.util.*;
import java.util.stream.*;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        List<Integer> data = IntStream.range(0, in.nextInt())
                .mapToObj(i -> in.nextInt()).collect(Collectors.toList());
        IntSummaryStatistics stats = data.stream().mapToInt(x -> x).summaryStatistics();
        if (stats.getCount() == 0) {
            System.out.println("empty");
        } else {
            System.out.printf("average %.2f%nhighest %d%n", stats.getAverage(), stats.getMax());
            Map<Integer, Long> bins = data.stream()
                    .collect(Collectors.groupingBy(x -> Math.min(x / 20, 4), Collectors.counting()));
            for (int b = 0; b < 5; b++) {
                System.out.println(b * 20 + " " + "*".repeat(bins.getOrDefault(b, 0L).intValue()));
            }
        }
    }
}
