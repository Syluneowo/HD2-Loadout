// Run only as the temporary copy created by the app after it verifies the ZIP.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("HD2-Updater")]
[assembly: AssemblyProduct("HD2-Loadout")]
[assembly: AssemblyDescription("HD2-Loadout portable updater")]
[assembly: AssemblyCompany("Syluneowo")]
[assembly: AssemblyCopyright("Copyright (c) 2026 HD2-Loadout contributors")]

internal static class Updater
{
    private static readonly string[] Folders = { "src", "tools", "runtime", "licenses" };
    private static readonly string[] Files = {
        "HD2-Loadout.exe", "HD2-Updater.exe", "HD2-Loadout.cmd", "Loadout-Keyboard.cmd",
        "Setup-Images.cmd", "START-HERE.txt", "THIRD-PARTY.txt", "LICENSE", "NOTICE.md",
        "README.md", "README.zh-CN.md", "CHANGELOG.md", "CONTRIBUTING.md", "requirements.txt", "Guide.html"
    };
    private static readonly string[] Personal = { "icons", "header.png", "user.png", "label.png" };
    private static string work, root, staged, backup, mode;

    private static void Require(bool ok)
    {
        if (!ok) throw new InvalidDataException("Unexpected update layout.");
    }

    // Refuse junctions and symbolic links, including in any directory above the installation.
    private static bool Exists(string path, bool directory)
    {
        FileAttributes attributes;
        try { attributes = File.GetAttributes(path); }
        catch (FileNotFoundException) { return false; }
        catch (DirectoryNotFoundException) { return false; }
        Require((attributes & FileAttributes.ReparsePoint) == 0);
        Require(((attributes & FileAttributes.Directory) != 0) == directory);
        return true;
    }

    private static void Inspect(string folder)
    {
        Require(Exists(folder, true));
        foreach (var child in new DirectoryInfo(folder).GetFileSystemInfos())
        {
            Require((child.Attributes & FileAttributes.ReparsePoint) == 0);
            Require(child.Name == child.Name.TrimEnd(' ', '.'));
            if ((child.Attributes & FileAttributes.Directory) != 0) Inspect(child.FullName);
        }
    }

    private static void Locate()
    {
        var here = new DirectoryInfo(AppDomain.CurrentDomain.BaseDirectory);
        Require(Regex.IsMatch(here.Name, @"\A\.hd2-update-[a-f0-9]{32}\z"));
        Require(here.Parent != null && here.Parent.Parent != null);
        Require(Regex.IsMatch(here.FullName, @"\A[A-Za-z]:\\"));
        for (DirectoryInfo dir = here; dir != null; dir = dir.Parent)
            Require(Exists(dir.FullName, true));
        root = here.Parent.FullName;
        work = here.FullName;
        staged = Path.Combine(work, "HD2-Loadout");
        backup = Path.Combine(work, "previous");
        Exists(Path.Combine(root, "data"), true); // Optional, but never redirect app data through a link.
    }

    private static void Validate(string home, bool next)
    {
        Require(Exists(home, true));
        if (next) Require(Directory.GetFileSystemEntries(home).Length == Folders.Length + Files.Length);
        foreach (string name in Folders)
        {
            string path = Path.Combine(home, name);
            if (Exists(path, true)) Inspect(path);
            else Require(!next);
        }
        foreach (string name in Files)
            Require(Exists(Path.Combine(home, name), false) || !next);
        foreach (string file in new[] { "HD2-Loadout.exe", "HD2-Updater.exe", @"src\app.py",
                                        @"src\assets\icons.json", @"runtime\pythonw.exe" })
        {
            string path = Path.Combine(home, file);
            Require(Exists(path, false) && new FileInfo(path).Length > 0);
        }
    }

    private static void WaitForApp(int pid)
    {
        Process app;
        try { app = Process.GetProcessById(pid); }
        catch (ArgumentException) { return; } // Already exited.
        using (app)
        {
            if (app.HasExited) return;
            string path;
            try { path = app.MainModule.FileName; }
            catch (Exception) { if (app.HasExited) return; throw; }
            Require(String.Equals(path, Path.Combine(root, @"runtime\pythonw.exe"), StringComparison.OrdinalIgnoreCase)
                 || String.Equals(path, Path.Combine(root, @"runtime\python.exe"), StringComparison.OrdinalIgnoreCase));
            Require(app.WaitForExit(30000));
        }
    }

    private static void CopyPersonal(string source, string target, bool directory)
    {
        if (!Exists(source, directory)) return;
        Require(!Exists(target, directory));
        if (!directory)
        {
            File.Copy(source, target, false);
            return;
        }
        Directory.CreateDirectory(target);
        foreach (var item in new DirectoryInfo(source).GetFileSystemInfos())
            CopyPersonal(item.FullName, Path.Combine(target, item.Name), item is DirectoryInfo);
    }

    // Record every successful same-volume rename. Undo in reverse order without deleting files.
    private sealed class Move
    {
        internal string From, To;
        internal bool Folder;

        internal void Apply(bool undo)
        {
            string source = undo ? To : From, dest = undo ? From : To;
            // Windows can retain short-lived locks just after an executable exits.
            for (int attempt = 0; ; attempt++)
            {
                Require(Exists(source, Folder) && !Exists(dest, Folder));
                try
                {
                    if (Folder) Directory.Move(source, dest);
                    else File.Move(source, dest);
                    return;
                }
                catch (IOException) { if (attempt == 4) throw; }
                catch (UnauthorizedAccessException) { if (attempt == 4) throw; }
                Thread.Sleep(200);
            }
        }
    }

    private static void Transfer(string from, string to, string name, bool folder, Stack<Move> history)
    {
        string source = Path.Combine(from, name);
        if (from == root && !Exists(source, folder)) return;
        var step = new Move { From = source, To = Path.Combine(to, name), Folder = folder };
        step.Apply(false);
        history.Push(step);
    }

    private static bool Restart()
    {
        string python = Path.Combine(root, @"runtime\pythonw.exe");
        string script = Path.Combine(root, @"src\app.py");
        Require(Exists(python, false) && Exists(script, false));
        var start = new ProcessStartInfo(python);
        start.UseShellExecute = false;
        start.WorkingDirectory = root;
        start.EnvironmentVariables["HD2_CONTROLLER_DIR"] = Path.Combine(root, @"data\controller");
        start.Arguments = "-B -X utf8 \"" + script + "\" --" + mode;
        using (Process app = Process.Start(start))
            return app != null && !app.WaitForExit(3000);
    }

    private static void Mark(string filename, string text)
    {
        using (var file = new FileStream(Path.Combine(work, filename), FileMode.CreateNew, FileAccess.Write))
        {
            byte[] bytes = Encoding.ASCII.GetBytes(text);
            file.Write(bytes, 0, bytes.Length);
        }
    }

    private static int Error(string zh, string en)
    {
        MessageBox.Show(zh + "\n\n" + en, "HD2-Loadout", MessageBoxButtons.OK, MessageBoxIcon.Error);
        return 1;
    }

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length == 0)
            return Error("请打开 HD2-Loadout.exe，点击窗口底部的「检查更新」。",
                         "Open HD2-Loadout.exe and click Check for updates at the bottom of the window.");
        string home = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, ".."));
        string name = @"Local\HD2-Loadout-Update-" + home.ToUpperInvariant().GetHashCode().ToString("X8");
        bool acquired;
        using (var guard = new Mutex(true, name, out acquired))
        {
            if (!acquired)
                return Error("正在更新配备助手，请稍后重试。", "An update is in progress. Try again later.");
            try { return Install(args); }
            finally { guard.ReleaseMutex(); }
        }
    }

    private static int Install(string[] args)
    {
        var history = new Stack<Move>(2 * (Folders.Length + Files.Length));
        bool canMark = false;
        try
        {
            int pid;
            Require(args.Length == 2 && (args[1] == "keyboard" || args[1] == "controller"));
            Require(Int32.TryParse(args[0], out pid) && pid > 0);
            mode = args[1];
            Locate();
            Require(!Exists(Path.Combine(work, "complete.txt"), false));
            Require(!Exists(Path.Combine(work, "failed.txt"), false));
            Require(!Exists(backup, true));
            canMark = true;
            WaitForApp(pid);
            Validate(root, false);
            Validate(staged, true);
            foreach (string item in Personal)
                CopyPersonal(Path.Combine(root, @"src\assets", item), Path.Combine(staged, @"src\assets", item), item == "icons");

            Directory.CreateDirectory(backup);
            foreach (string name in Folders) Transfer(root, backup, name, true, history);
            foreach (string name in Files) Transfer(root, backup, name, false, history);
            foreach (string name in Folders) Transfer(staged, root, name, true, history);
            foreach (string name in Files) Transfer(staged, root, name, false, history);
            Require(Restart());
        }
        catch (Exception)
        {
            bool restored = true;
            bool changed = history.Count > 0;
            while (history.Count > 0)
            {
                try { history.Pop().Apply(true); }
                catch (Exception) { restored = false; }
            }
            if (canMark)
            {
                try { Mark("failed.txt", "failed\n"); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
            if (!restored)
                return Error("更新中断，未能完整恢复程序。请保留更新目录中的 previous 备份并关闭其他助手窗口。",
                             "Rollback was incomplete. Keep the previous folder in the update directory and close any other copies.");
            if (changed)
            {
                try { Restart(); }
                catch (Exception) { }
            }
            return Error("更新未完成，旧版已保留。请确认文件夹可写，关闭其他助手窗口后重试。",
                         "Update failed. The previous version was kept. Check folder permissions and close other copies before retrying.");
        }
        try { Mark("complete.txt", "ok\n"); }
        catch (Exception)
        {
            return Error("新版已启动，但无法记录更新结果。已保留旧版备份。",
                         "The new app started but the update status could not be saved. The backup was kept.");
        }
        return 0;
    }
}
