import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Scanner;

public class Main {
    static Map<String, Integer> accounts = new LinkedHashMap<>();

//%%
    static void openAccount(String name) {
        if (accounts.containsKey(name)) {
            System.out.println("error");
        } else {
            accounts.put(name, 0);
        }
    }

//%%
    static void deposit(String name, int amount) {
        if (!accounts.containsKey(name)) {
            System.out.println("error");
        } else {
            accounts.put(name, accounts.get(name) + amount);
        }
    }

//%%
    static void withdraw(String name, int amount) {
        if (!accounts.containsKey(name) || accounts.get(name) < amount) {
            System.out.println("error");
        } else {
            accounts.put(name, accounts.get(name) - amount);
        }
    }

//%%
    static void move(String source, String target, int amount) {
        if (!accounts.containsKey(source) || !accounts.containsKey(target)) {
            System.out.println("error");
        } else if (accounts.get(source) < amount) {
            System.out.println("error");
        } else {
            accounts.put(source, accounts.get(source) - amount);
            accounts.put(target, accounts.get(target) + amount);
        }
    }

//%%
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);
        int commands = input.nextInt();
        for (int number = 0; number < commands; number++) {
            String action = input.next();
            String name = input.next();
            if (action.equals("open")) {
                openAccount(name);
            } else if (action.equals("deposit")) {
                deposit(name, input.nextInt());
            } else if (action.equals("withdraw")) {
                withdraw(name, input.nextInt());
            } else {
                String other = input.next();
                move(name, other, input.nextInt());
            }
        }
        //@ int total = summary(); | static int summary() { | return total; }
        int total = 0;
        for (String owner : accounts.keySet()) {
            System.out.println(owner + " " + accounts.get(owner));
            total += accounts.get(owner);
        }
        //@@
        System.out.println("total " + total);
    }
}
