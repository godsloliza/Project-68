import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Scanner;

public class Main {
    record Student(String name, int score) {
        char grade() {
            return switch (score / 10) {
                case 8, 9, 10 -> 'A';
                case 7 -> 'B';
                case 6 -> 'C';
                case 5 -> 'D';
                default -> 'F';
            };
        }
    }

    static class Room {
        private final List<Student> students = new ArrayList<>();

        void add(Student student) {
            students.add(student);
            System.out.println(student.name() + " " + student.grade());
        }

        double average() {
            double sum = 0;
            for (Student s : students) sum += s.score();
            return sum / students.size();
        }

        Student best() {
            return Collections.min(students, Comparator.comparingInt(s -> -s.score()));
        }
    }

    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        int left = scanner.nextInt();
        Room room = new Room();
        while (left-- > 0) room.add(new Student(scanner.next(), scanner.nextInt()));
        System.out.println("average " + String.format("%.2f", room.average()));
        System.out.println("best " + room.best().name());
    }
}
