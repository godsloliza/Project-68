import java.util.PriorityQueue;
import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        PriorityQueue<Integer> heap = new PriorityQueue<>();
        final int n = sc.nextInt();
        while (heap.size() < n) heap.add(sc.nextInt());
        StringBuilder line = new StringBuilder();
        double middle = 0;
        Integer last = null;
        int unique = 0, taken = 0;
        while (!heap.isEmpty()) {
            Integer x = heap.poll();
            if (!x.equals(last)) unique++;
            if (taken == n / 2) middle = n % 2 == 1 ? x : (x + last) / 2.0;
            line.append(x).append(" ");
            last = x;
            taken++;
        }
        System.out.println(line.toString().trim());
        System.out.println("median " + middle);
        System.out.println("unique " + unique);
    }
}
