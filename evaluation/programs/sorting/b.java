import java.util.Arrays;
import java.util.Scanner;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int n = in.nextInt();
        int[] v = IntStream.generate(in::nextInt).limit(n).sorted().toArray();
        System.out.println(Arrays.stream(v).mapToObj(Integer::toString).collect(Collectors.joining(" ")));
        System.out.printf("median %.1f%n", (v[n / 2] + v[(n - 1) / 2]) / 2.0);
        System.out.println("unique " + Arrays.stream(v).distinct().count());
    }
}
