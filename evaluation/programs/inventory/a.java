import java.util.HashMap;
import java.util.Map;
import java.util.Scanner;

public class Main {
    static Map<String, Integer> stock = new HashMap<>();

//%%
    static void addItem(String name, int amount) {
        if (stock.containsKey(name)) {
            stock.put(name, stock.get(name) + amount);
        } else {
            stock.put(name, amount);
        }
    }

//%%
    static void sellItem(String name, int amount) {
        if (!stock.containsKey(name) || stock.get(name) < amount) {
            System.out.println("not enough");
        } else {
            stock.put(name, stock.get(name) - amount);
            System.out.println("ok");
        }
    }

//%%
    static void showItem(String name) {
        int amount = 0;
        if (stock.containsKey(name)) {
            amount = stock.get(name);
        }
        System.out.println(name + " " + amount);
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int commands = input.nextInt();
        for (int number = 0; number < commands; number++) {
            String action = input.next();
            String name = input.next();
            if (action.equals("show")) {
                showItem(name);
            } else {
                int amount = input.nextInt();
                if (action.equals("add")) {
                    addItem(name, amount);
                } else {
                    sellItem(name, amount);
                }
            }
        }
        //@ int left = countLeft(); | static int countLeft() { | return left; }
        int left = 0;
        for (String item : stock.keySet()) {
            if (stock.get(item) > 0) {
                left++;
            }
        }
        //@@
        System.out.println("items " + left);
    }
}
