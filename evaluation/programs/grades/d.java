import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.StringTokenizer;

public class Main {
    public static void main(String[] args) throws IOException {
        BufferedReader br = new BufferedReader(new InputStreamReader(System.in));
        final int n = Integer.parseInt(br.readLine().trim());
        String winner = null, line;
        long sum = 0;
        int top = Integer.MIN_VALUE, i = 0;
        while (i < n && (line = br.readLine()) != null) {
            StringTokenizer st = new StringTokenizer(line);
            String who = st.nextToken();
            int mark = Integer.parseInt(st.nextToken());
            char g = mark < 50 ? 'F' : mark < 60 ? 'D' : mark < 70 ? 'C' : mark < 80 ? 'B' : 'A';
            System.out.println(who + ' ' + g);
            sum += mark;
            if (top < mark) {
                winner = who;
                top = mark;
            }
            i++;
        }
        System.out.printf("average %.2f%nbest %s%n", 1.0 * sum / n, winner);
    }
}
