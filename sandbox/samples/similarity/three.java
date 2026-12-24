import java.io.*;

class Report {
    private long sum;
    private int size, best;
    private final StringBuilder[] bars = new StringBuilder[5];

    Report() {
        for (int i = 0; i < 5; i++) bars[i] = new StringBuilder(i * 20 + " ");
    }

    void add(int value) {
        sum += value;
        size++;
        best = Math.max(best, value);
        bars[value >= 80 ? 4 : value / 20].append('*');
    }

    @Override
    public String toString() {
        if (size == 0) return "empty";
        String head = String.format("average %.2f%nhighest %d%n", (double) sum / size, best);
        return head + String.join(System.lineSeparator(), bars);
    }
}

public class Main {
    public static void main(String[] args) throws IOException {
        BufferedReader reader = new BufferedReader(new InputStreamReader(System.in));
        Report report = new Report();
        int left = Integer.parseInt(reader.readLine().trim());
        while (left-- > 0) {
            report.add(Integer.parseInt(reader.readLine().trim()));
        }
        System.out.println(report);
    }
}
