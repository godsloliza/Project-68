import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.HashMap;
import java.util.TreeSet;

public class Main {
    public static void main(String[] args) throws IOException {
        var in = new BufferedReader(new InputStreamReader(System.in));
        in.readLine();
        HashMap<String, Integer> times = new HashMap<>();
        int most = 0;
        for (String w : in.readLine().trim().split("\\s+")) {
            Integer before = times.get(w);
            int now = before == null ? 1 : before + 1;
            times.put(w, now);
            if (now > most) most = now;
        }
        Object[] levels = new Object[most + 1];
        for (String w : times.keySet()) {
            int t = times.get(w);
            if (levels[t] == null) levels[t] = new TreeSet<String>();
            ((TreeSet<String>) levels[t]).add(w);
        }
        for (int t = most; t > 0; t--) {
            if (levels[t] == null) continue;
            for (Object w : (TreeSet<?>) levels[t]) System.out.println(w + " " + t);
        }
        System.out.println("different " + times.size());
    }
}
