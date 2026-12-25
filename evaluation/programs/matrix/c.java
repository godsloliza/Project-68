import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int height = sc.nextInt(), width = sc.nextInt();
        StringBuilder[] lines = new StringBuilder[width];
        StringBuilder sums = new StringBuilder("sums");
        Integer top = null;
        int k = 0, running = 0;
        while (k < height * width) {
            int value = sc.nextInt(), column = k % width;
            if (lines[column] == null) lines[column] = new StringBuilder();
            lines[column].append(value).append(' ');
            running += value;
            top = top == null ? value : Math.max(top, value);
            if (++k % width == 0) {
                sums.append(' ').append(running);
                running = 0;
            }
        }
        for (StringBuilder line : lines) System.out.println(line);
        System.out.println(sums);
        System.out.println("max " + top);
    }
}
