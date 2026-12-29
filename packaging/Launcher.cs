using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using Microsoft.Win32;

[assembly: AssemblyTitle("Proton Bridge Adapter")]
[assembly: AssemblyDescription("Local IMAP and SMTP command-line adapter for Proton Mail Bridge")]
[assembly: AssemblyCompany("TinkerBlazed")]
[assembly: AssemblyProduct("Proton Bridge Adapter")]
[assembly: AssemblyVersion("0.1.0.0")]
[assembly: AssemblyFileVersion("0.1.0.0")]

internal static class Launcher {
    const string Version = "0.1.0";
    static string Root { get { return AppDomain.CurrentDomain.BaseDirectory; } }
    // Windows CreateProcess argument quoting: preserve empty strings, quotes,
    // and trailing backslashes. Never invoke cmd.exe or interpolate a shell command.
    static string Quote(string s) {
        var b = new StringBuilder("\"");
        int slashes = 0;
        foreach (char c in s) {
            if (c == '\\') { slashes++; continue; }
            if (c == '"') { b.Append('\\', slashes * 2 + 1); b.Append(c); }
            else { b.Append('\\', slashes); b.Append(c); }
            slashes = 0;
        }
        b.Append('\\', slashes * 2); b.Append('"');
        return b.ToString();
    }
    static string First(params string[] paths) {
        return paths.FirstOrDefault(p => !String.IsNullOrEmpty(p) && Path.IsPathRooted(p) && File.Exists(p));
    }
    static string PythonRegistered(RegistryKey hive) {
        using (var key = hive.OpenSubKey(@"Software\Python\PythonCore\3.13\InstallPath")) {
            if (key == null) return null;
            var executable = key.GetValue("ExecutablePath") as string;
            if (!String.IsNullOrEmpty(executable)) return executable;
            var dir = key.GetValue(null) as string;
            return String.IsNullOrEmpty(dir) ? null : Path.Combine(dir, "python.exe");
        }
    }
    static string ResolvePython() {
        return First(PythonRegistered(Registry.CurrentUser), PythonRegistered(Registry.LocalMachine),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\python.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Python313\python.exe"));
    }
    static string ResolvePyLauncher() {
        return First(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "py.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Launcher\py.exe"));
    }
    static string ResolvePowerShell() {
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string found = First(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"PowerShell\7\pwsh.exe"),
            Path.Combine(local, @"Microsoft\WindowsApps\pwsh.exe"),
            Path.Combine(local, @"Programs\PowerShell\7\pwsh.exe"));
        if (found != null) return found;
        foreach (string entry in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';')) {
            string dir = Environment.ExpandEnvironmentVariables(entry.Trim().Trim('"'));
            if (!Path.IsPathRooted(dir) || String.Equals(dir, Environment.CurrentDirectory, StringComparison.OrdinalIgnoreCase)) continue;
            found = First(Path.Combine(dir, "pwsh.exe"));
            if (found != null) return found;
        }
        return null;
    }
    static int Run(string file, string[] args, string pwsh) {
        var psi = new ProcessStartInfo(file, String.Join(" ", args.Select(Quote))) {
            UseShellExecute = false, CreateNoWindow = false
        };
        // Pass only the path of the local verified dependency, not a shell expression.
        if (pwsh != null) psi.EnvironmentVariables["PROTON_BRIDGE_ADAPTER_PWSH"] = pwsh;
        using (var p = Process.Start(psi)) { p.WaitForExit(); return p.ExitCode; }
    }
    static void Help() {
        Console.WriteLine("Proton Bridge Adapter " + Version + "\nUnofficial local Windows CLI for Proton Mail Bridge.\n\nUsage: proton-bridge-adapter <command> [options]\n  setup --imap-port N --smtp-port N    Enroll a signed-in local Bridge\n  status                              Verify enrolled IMAP and SMTP\n  folders                             List mailbox names\n  search --help                       Search bounded headers\n  read --help                         Read one UID (read-only)\n  send-approved --help                Send only an explicitly reviewed draft\n  enroll-certificates                 Internal enrollment command\n  --version                           Print version\n\nRequires Python 3.13, PowerShell 7, and a signed-in Proton Mail Bridge. Installation alone does not connect to mail.");
    }
    static int Main(string[] args) {
        try {
            if (args.Length == 0 || args[0] == "--help" || args[0] == "-h") { Help(); return 0; }
            if (args.Length == 1 && args[0] == "--version") { Console.WriteLine(Version); return 0; }
            string pwsh = ResolvePowerShell();
            if (args[0] == "setup") {
                if (args.Length == 2 && (args[1]=="--help" || args[1]=="-h")) {
                    Console.WriteLine("Usage: proton-bridge-adapter setup --imap-port N --smtp-port N\nUse the actual STARTTLS ports shown in Proton Mail Bridge mailbox details. Credentials are prompted locally; existing enrollment is never overwritten."); return 0;
                }
                if (pwsh==null) { Console.Error.WriteLine("Install PowerShell 7 before setup."); return 3; }
            }
            string python = ResolvePython();
            if (python != null) return Run(python, new [] {Path.Combine(Root,"bridge.py")}.Concat(args).ToArray(), pwsh);
            string py = ResolvePyLauncher();
            if (py != null) return Run(py, new [] {"-3.13",Path.Combine(Root,"bridge.py")}.Concat(args).ToArray(), pwsh);
            Console.Error.WriteLine("Python 3.13 is required. Install it from python.org or WinGet (Python.Python.3.13).");
            return 3;
        } catch (Exception ex) {
            // Never print arbitrary exception messages or the user's arguments.
            Console.Error.WriteLine("Adapter launcher stopped: " + ex.GetType().Name);
            return 1;
        }
    }
}
