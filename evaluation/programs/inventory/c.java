import java.util.ArrayList;
import java.util.List;
import java.util.Scanner;

public class Main {
    static class Item {
        final String name;
        private int amount;

        Item(String name) {
            this.name = name;
        }

        void add(int k) {
            amount += k;
        }

        void take(int k) {
            if (k > amount) throw new IllegalStateException("not enough");
            amount -= k;
        }

        boolean any() {
            return amount > 0;
        }

        public String toString() {
            return name + " " + amount;
        }
    }

    private final List<Item> items = new ArrayList<>();

    private Item find(String name) {
        for (Item item : items) {
            if (item.name.equals(name)) return item;
        }
        Item fresh = new Item(name);
        items.add(fresh);
        return fresh;
    }

    private String execute(Scanner in) {
        String verb = in.next();
        Item item = find(in.next());
        if (verb.equals("show")) return item + "\n";
        int k = in.nextInt();
        if (verb.equals("add")) {
            item.add(k);
            return "";
        }
        try {
            item.take(k);
            return "ok\n";
        } catch (IllegalStateException e) {
            return e.getMessage() + "\n";
        }
    }

    public static void main(String[] args) {
        Main shop = new Main();
        Scanner in = new Scanner(System.in);
        int n = in.nextInt();
        while (n > 0) {
            System.out.print(shop.execute(in));
            n--;
        }
        System.out.println("items " + shop.items.stream().filter(Item::any).count());
    }
}
