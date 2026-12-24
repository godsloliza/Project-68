using System;
using System.Collections.Generic;

public class Student(string name, int score)
{
    public required string Id { get; init; }
    public string Name => name;
    public string Grade => score switch { >= 80 => "A", >= 50 and < 80 => "C", _ => "F" };
}

public class Program
{
    public static void Main()
    {
        List<int> scores = [90, 60, 30];
        foreach (var s in scores)
        {
            var student = new Student("test", s) { Id = $"{s}" };
            Console.WriteLine($"""{student.Name} {student.Grade}""");
        }
    }
}
