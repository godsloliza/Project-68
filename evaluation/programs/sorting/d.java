import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.HashSet;
import java.util.Set;
import java.util.StringTokenizer;

public class Main {
    private static void mergeSort(int[] a, int[] work, int from, int to) {
        if (to - from < 2) return;
        int mid = (from + to) >>> 1;
        mergeSort(a, work, from, mid);
        mergeSort(a, work, mid, to);
        int i = from, j = mid;
        for (int k = from; k < to; k++) {
            boolean left = j >= to || (i < mid && a[i] <= a[j]);
            work[k] = left ? a[i++] : a[j++];
        }
        System.arraycopy(work, from, a, from, to - from);
    }

    public static void main(String[] args) throws IOException {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        int[] a = new int[Integer.parseInt(in.readLine().trim())];
        Set<Integer> seen = new HashSet<>();
        StringTokenizer parts = new StringTokenizer(in.readLine());
        for (int i = 0; i < a.length; i++) seen.add(a[i] = Integer.parseInt(parts.nextToken()));
        mergeSort(a, new int[a.length], 0, a.length);
        String gap = "";
        for (int x : a) {
            System.out.print(gap + x);
            gap = " ";
        }
        int half = a.length / 2;
        float median = a.length % 2 == 0 ? (a[half - 1] + a[half]) / 2f : a[half];
        System.out.printf("%nmedian %.1f%nunique %d%n", median, seen.size());
    }
}
