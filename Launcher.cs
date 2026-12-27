using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("NHL 27 Be a Pro Editor")]
[assembly: AssemblyVersion("1.0.0.0")]
class Editor {
  [STAThread]
  static int Main(string[] args) {
    try {
      string home = AppDomain.CurrentDomain.BaseDirectory;
      string app = Path.Combine(home,"editor","app.py");
      string python = Path.Combine(home,"runtime","pythonw.exe");
      if (!File.Exists(python) || !File.Exists(app)) throw new Exception("Extract the entire ZIP before opening the editor.");
      string command = "-I -B \"" + app + "\"";
      for (int i=0; i<args.Length; ++i) {
        string a=args[i];
        if (a=="--self-test") command+=" "+a;
        else if ((a=="--save-dir" || a=="--faceoff-dir") && i+1<args.Length) {
          string p=Path.GetFullPath(args[++i]);
          if (p.Contains("\"")) throw new ArgumentException();
          command+=" "+a+" \""+p+(p.EndsWith("\\")?"\\":"")+"\"";
        } else throw new ArgumentException("Use --save-dir or --faceoff-dir followed by a folder.");
      }
      var start=new ProcessStartInfo(python,command);
      start.WorkingDirectory=home;
      start.UseShellExecute=false;
      using(var process=Process.Start(start)) {
        process.WaitForExit();
        if(process.ExitCode!=0 && Array.IndexOf(args,"--self-test")<0)
          throw new Exception("The editor couldn't start. Extract the whole download into a new folder and try again.");
        return process.ExitCode;
      }
    } catch(Exception e) {
      if(Array.IndexOf(args,"--self-test")<0) MessageBox.Show(e.Message,"NHL 27 Be a Pro Editor",MessageBoxButtons.OK,MessageBoxIcon.Error);
      return 1;
    }
  }
}
