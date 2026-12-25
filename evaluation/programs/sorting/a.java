import java.util.Scanner;

public class Main {
//%%
    static void sort(int[] values) {
        int size = values.length;
        for (int start = 0; start < size - 1; start++) {
            int smallest = start;
            for (int place = start + 1; place < size; place++) {
                if (values[place] < values[smallest]) {
                    smallest = place;
                }
            }
            int kept = values[start];
            values[start] = values[smallest];
            values[smallest] = kept;
        }
    }

//%%
    static double median(int[] values) {
        int middle = values.length / 2;
        if (values.length % 2 == 1) {
            return values[middle];
        }
        return (values[middle - 1] + values[middle]) / 2.0;
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int size = input.nextInt();
        int[] values = new int[size];
        for (int index = 0; index < size; index++) {
            values[index] = input.nextInt();
        }
        sort(values);
        for (int item = 0; item < size; item++) {
            System.out.print(values[item] + " ");
        }
        System.out.println();
        System.out.println("median " + median(values));
        //@ int unique = countUnique(values, size); | static int countUnique(int[] values, int size) { | return unique; }
        int unique = 1;
        for (int spot = 1; spot < size; spot++) {
            if (values[spot] != values[spot - 1]) {
                unique++;
            }
        }
        //@@
        System.out.println("unique " + unique);
    }
}
