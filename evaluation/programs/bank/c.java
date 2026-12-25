import java.util.ArrayList;
import java.util.List;
import java.util.Scanner;

public class Main {
    static class BankException extends Exception {
    }

    static class Account {
        private final String id;
        private int balance;

        Account(String id) {
            this.id = id;
        }

        String getId() {
            return id;
        }

        int getBalance() {
            return balance;
        }

        void change(int by) throws BankException {
            if (balance + by < 0) throw new BankException();
            balance += by;
        }
    }

    static class Bank {
        final List<Account> accounts = new ArrayList<>();

        Account find(String id) throws BankException {
            return accounts.stream().filter(a -> a.getId().equals(id)).findFirst()
                .orElseThrow(BankException::new);
        }

        void create(String id) throws BankException {
            for (Account a : accounts) {
                if (a.getId().equals(id)) throw new BankException();
            }
            accounts.add(new Account(id));
        }

        void transfer(String from, String to, int amount) throws BankException {
            Account target = find(to);
            find(from).change(-amount);
            target.change(amount);
        }
    }

    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        Bank bank = new Bank();
        int count = Integer.parseInt(scanner.nextLine());
        for (int i = 0; i < count; i++) {
            String[] p = scanner.nextLine().split(" ");
            try {
                switch (p[0]) {
                    case "open":
                        bank.create(p[1]);
                        break;
                    case "deposit":
                        bank.find(p[1]).change(Integer.parseInt(p[2]));
                        break;
                    case "withdraw":
                        bank.find(p[1]).change(-Integer.parseInt(p[2]));
                        break;
                    default:
                        bank.transfer(p[1], p[2], Integer.parseInt(p[3]));
                }
            } catch (BankException e) {
                System.out.println("error");
            }
        }
        int total = 0;
        for (Account a : bank.accounts) {
            System.out.println(a.getId() + " " + a.getBalance());
            total += a.getBalance();
        }
        System.out.println("total " + total);
    }
}
