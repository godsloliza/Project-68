import java.util.Arrays;
import java.util.Scanner;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class Main {
    static String join(IntStream numbers) {
        return numbers.mapToObj(String::valueOf).collect(Collectors.joining(" "));
    }

    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int n = in.nextInt(), m = in.nextInt();
        int[][] grid = IntStream.range(0, n)
            .mapToObj(r -> IntStream.range(0, m).map(c -> in.nextInt()).toArray())
            .toArray(int[][]::new);
        IntStream.range(0, m).forEach(c -> System.out.println(join(Arrays.stream(grid).mapToInt(r -> r[c]))));
        System.out.println("sums " + join(Arrays.stream(grid).mapToInt(r -> Arrays.stream(r).sum())));
        System.out.println("max " + Arrays.stream(grid).flatMapToInt(Arrays::stream).max().getAsInt());
    }
}
