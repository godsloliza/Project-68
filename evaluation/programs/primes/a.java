import java.util.ArrayList;
import java.util.List;
import java.util.Scanner;

public class Main {
//%%
    static boolean isPrime(int number) {
        if (number < 2) {
            return false;
        }
        for (int divisor = 2; divisor * divisor <= number; divisor++) {
            if (number % divisor == 0) {
                return false;
            }
        }
        return true;
    }

//%%
    static void show(List<Integer> values) {
        if (values.isEmpty()) {
            System.out.print("none");
        }
        for (int index = 0; index < values.size(); index++) {
            System.out.print(values.get(index) + " ");
        }
        System.out.println();
        System.out.println("count " + values.size());
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int low = input.nextInt();
        int high = input.nextInt();
        //@ List<Integer> found = collect(low, high); | static List<Integer> collect(int low, int high) { | return found; }
        List<Integer> found = new ArrayList<>();
        for (int candidate = low; candidate <= high; candidate++) {
            if (isPrime(candidate)) {
                found.add(candidate);
            }
        }
        //@@
        show(found);
    }
}
