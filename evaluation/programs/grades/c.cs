using System;
using System.Collections.Generic;

class Student
{
    public string Name { get; }
    public int Score { get; }

    public Student(string line)
    {
        int gap = line.IndexOf(' ');
        Name = line.Substring(0, gap);
        Score = int.Parse(line.Substring(gap + 1));
    }

    public char Grade => "FFFFFDCBAAA"[Score / 10];

    public override string ToString() => Name + " " + Grade;
}

class Room
{
    readonly List<Student> students = new List<Student>();

    public void Read()
    {
        int left = Convert.ToInt32(Console.ReadLine());
        while (left-- > 0) students.Add(new Student(Console.ReadLine().Trim()));
    }

    public void Print()
    {
        double sum = 0;
        Student best = students[0];
        students.ForEach(Console.WriteLine);
        foreach (Student s in students)
        {
            sum += s.Score;
            if (s.Score > best.Score) best = s;
        }
        Console.WriteLine("average {0:0.00}", sum / students.Count);
        Console.WriteLine("best {0}", best.Name);
    }
}

class Program
{
    static void Main()
    {
        Room room = new Room();
        room.Read();
        room.Print();
    }
}
