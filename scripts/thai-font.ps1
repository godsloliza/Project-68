# ฟอนต์ปกติของหน้าต่าง cmd (Consolas) ไม่มีอักษรไทย จึงเปลี่ยนเป็น Tahoma เฉพาะหน้าต่างนี้
# ถ้าเปลี่ยนไม่ได้ให้ทำงานต่อ เพราะมีผลแค่การแสดงผล
try {
    Add-Type -ErrorAction Stop @'
using System;
using System.Runtime.InteropServices;
public static class ThaiConsole {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct FontInfo {
        public uint Size; public uint Index; public short Width; public short Height;
        public uint Family; public uint Weight;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string Face;
    }
    [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int id);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern bool SetCurrentConsoleFontEx(IntPtr console, bool maximum, ref FontInfo font);
    public static void Use(string face, short height) {
        var font = new FontInfo { Height = height, Family = 54, Weight = 400, Face = face };
        font.Size = (uint)Marshal.SizeOf(font);
        SetCurrentConsoleFontEx(GetStdHandle(-11), false, ref font);
    }
}
'@
    [ThaiConsole]::Use('Tahoma', 20)
} catch { }
