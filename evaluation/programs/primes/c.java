import java.util.List;
import java.util.Scanner;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class Main {
    public static void main(String[] args) {
        try (var scanner = new Scanner(System.in)) {
            int from = scanner.nextInt();
            int to = scanner.nextInt();
            List<String> primes = IntStream.rangeClosed(Math.max(2, from), to)
                .filter(n -> IntStream.rangeClosed(2, (int) Math.sqrt(n)).noneMatch(d -> n % d == 0))
                .mapToObj(Integer::toString)
                .collect(Collectors.toList());
            System.out.println(primes.isEmpty() ? "none" : String.join(" ", primes));
            System.out.printf("count %d%n", primes.size());
        }
    }
}
