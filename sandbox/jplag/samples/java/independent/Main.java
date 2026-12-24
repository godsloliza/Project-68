import java.util.*;
import java.util.stream.*;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int n = in.nextInt();
        List<Integer> marks = new ArrayList<>();
        while (marks.size() < n) {
            marks.add(in.nextInt());
        }
        IntSummaryStatistics stats = marks.stream().mapToInt(Integer::intValue).summaryStatistics();
        String line = marks.stream().sorted().map(String::valueOf).collect(Collectors.joining(" "));
        System.out.println(line);
        System.out.println(stats.getAverage());
        System.out.println(stats.getMax());
    }
}
