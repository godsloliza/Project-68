import java.io.IOException;
import java.io.PrintWriter;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.lang.reflect.AccessFlag;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.jar.Attributes;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import java.util.jar.Manifest;
import javax.tools.ToolProvider;

/**
 * คอมไพล์โค้ดของนักศึกษา หาคลาสที่มี main แล้วสร้าง jar ไม่มีการรันโค้ดของนักศึกษาในขั้นนี้
 * annotation processor ปิดด้วย -proc:none และหาคลาสหรือซอร์สอื่นนอกจากไฟล์ที่ระบุไม่ได้
 */
public class Build {
    record Entry(String name, String simple) {}

    public static void main(String[] args) throws IOException {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var errors = new PrintWriter(System.err, true);
        var classes = Files.createDirectory(Path.of("/work/.classes"));
        var options = List.of("-proc:none", "-implicit:none", "-encoding", "UTF-8", "-d", classes.toString(),
                "-classpath", "/opt/oj/empty", "-sourcepath", "/opt/oj/empty");
        try (var files = compiler.getStandardFileManager(null, Locale.ENGLISH, StandardCharsets.UTF_8)) {
            var units = files.getJavaFileObjects(List.of(args).subList(1, args.length).toArray(String[]::new));
            if (!compiler.getTask(errors, files, null, options, null, units).call()) System.exit(1);
        }
        List<Path> compiled;
        try (var tree = Files.walk(classes)) {
            compiled = tree.filter(Files::isRegularFile).sorted().toList();
        }
        var entries = new ArrayList<Entry>();
        for (var path : compiled) {
            var model = ClassFile.of().parse(path);
            if (startsHere(model)) {
                var name = model.thisClass().asInternalName().replace('/', '.');
                entries.add(new Entry(name, name.substring(name.lastIndexOf('.') + 1)));
            }
        }
        var chosen = entries.size() == 1 ? entries : entries.stream().filter(e -> e.simple().equals("Main")).toList();
        if (chosen.size() != 1) {
            errors.println(entries.isEmpty()
                    ? "ไม่พบเมธอด main โปรแกรมต้องมีคลาสที่มี public static void main(String[] args)"
                    : "มี main หลายคลาส (" + String.join(", ", entries.stream().map(Entry::name).toList())
                            + ") ให้เหลือคลาสเดียว หรือตั้งชื่อคลาสเริ่มว่า Main");
            System.exit(1);
        }
        var manifest = new Manifest();
        manifest.getMainAttributes().put(Attributes.Name.MANIFEST_VERSION, "1.0");
        manifest.getMainAttributes().put(Attributes.Name.MAIN_CLASS, chosen.getFirst().name());
        try (var jar = new JarOutputStream(Files.newOutputStream(Path.of(args[0])), manifest)) {
            for (var path : compiled) {
                jar.putNextEntry(new JarEntry(classes.relativize(path).toString()));
                Files.copy(path, jar);
            }
        }
    }

    /** กติกาเดียวกับตัวเปิดโปรแกรมของ Java 25 (JEP 512) */
    static boolean startsHere(ClassModel model) {
        var instantiable = !model.flags().has(AccessFlag.ABSTRACT) && model.methods().stream().anyMatch(m ->
                m.methodName().equalsString("<init>") && m.methodType().equalsString("()V")
                        && !m.flags().has(AccessFlag.PRIVATE));
        return model.methods().stream().anyMatch(m -> isMain(m) && (m.flags().has(AccessFlag.STATIC) || instantiable));
    }

    static boolean isMain(MethodModel method) {
        var type = method.methodType().stringValue();
        return method.methodName().equalsString("main") && !method.flags().has(AccessFlag.PRIVATE)
                && (type.equals("([Ljava/lang/String;)V") || type.equals("()V"));
    }
}
