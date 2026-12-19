// Windows GUI entry point for the extracted portable package.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("HD2-Loadout")]
[assembly: AssemblyProduct("HD2-Loadout")]
[assembly: AssemblyDescription("HD2-Loadout for Windows")]
[assembly: AssemblyCompany("Syluneowo")]
[assembly: AssemblyCopyright("Copyright (c) 2026 HD2-Loadout contributors")]

internal static class Launcher
{
    private static int Error(string zh, string en)
    {
        MessageBox.Show(zh + "\n\n" + en, "HD2-Loadout", MessageBoxButtons.OK, MessageBoxIcon.Error);
        return 1;
    }

    [STAThread]
    private static int Main(string[] args)
    {
        bool keyboard = false, controller = false, auto = false;
        foreach (string arg in args)
        {
            switch (arg)
            {
                case "--keyboard": keyboard = true; break;
                case "--controller": controller = true; break;
                case "--auto": auto = true; break;
                default:
                    return Error("请双击 HD2-Loadout.exe 启动。可选参数为 --keyboard、--controller、--auto。",
                                 "Double-click HD2-Loadout.exe to start. Optional flags are --keyboard, --controller and --auto.");
            }
        }
        if (keyboard && controller)
            return Error("请选择键鼠或手柄中的一种模式。", "Choose either --keyboard or --controller.");

        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, @"runtime\pythonw.exe");
        string script = Path.Combine(root, @"src\app.py");
        if (!File.Exists(python) || !File.Exists(script))
            return Error("没有找到启动文件。请先完整解压 ZIP，保持 HD2-Loadout.exe 与 runtime、src 文件夹在同一目录。",
                         "Startup files are missing. Extract the entire ZIP and keep HD2-Loadout.exe beside the runtime and src folders.");

        // Use only the package's interpreter. No shell or user-supplied command strings.
        var start = new ProcessStartInfo(python);
        start.UseShellExecute = false;
        start.WorkingDirectory = root;
        start.EnvironmentVariables["HD2_CONTROLLER_DIR"] = Path.Combine(root, @"data\controller");
        start.Arguments = "-B -X utf8 \"" + script + "\"";
        if (keyboard) start.Arguments += " --keyboard";
        if (controller) start.Arguments += " --controller";
        if (auto) start.Arguments += " --auto";

        try
        {
            using (Process app = Process.Start(start))
            {
                // Catch early import failures while letting an existing instance activate normally.
                if (app != null && (!app.WaitForExit(3000) || app.ExitCode == 0))
                    return 0;
            }
        }
        catch (System.ComponentModel.Win32Exception)
        {
            return Error("Windows 无法启动 runtime 文件夹中的 pythonw.exe。请检查解压目录和运行权限。",
                         "Windows could not start the bundled pythonw.exe. Check the extracted folder and its permissions.");
        }
        return Error("启动失败。请将完整 ZIP 解压到有写入权限的新文件夹，然后重试。",
                     "The app could not start. Extract the complete ZIP into a new writable folder and try again.");
    }
}
