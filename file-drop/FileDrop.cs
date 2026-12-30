using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

internal static class FileDrop
{
    private static readonly JavaScriptSerializer Json = new JavaScriptSerializer();

    [STAThread]
    private static void Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(folder, "runtime-python", "python.exe");
        if (!File.Exists(python))
            python = Path.GetFullPath(Path.Combine(folder, "..", "runtime-python", "python.exe"));
        Process server = null;
        try
        {
            if (!File.Exists(python)) throw new IOException("Extract the entire ByteOS File Drop package first.");
            server = Process.Start(new ProcessStartInfo(python, "inbox.py") {
                WorkingDirectory = folder, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true
            });
            string url = (string)ReadReply(server)["url"];
            using (Form form = CreateWindow(server, url, args)) Application.Run(form);
        }
        catch (Exception e)
        {
            MessageBox.Show(e.Message, "ByteOS File Drop", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally
        {
            if (server != null)
            {
                if (!server.HasExited)
                {
                    server.StandardInput.Close();
                    if (!server.WaitForExit(2000)) server.Kill();
                }
                server.Dispose();
            }
        }
    }

    private static Dictionary<string, object> ReadReply(Process server)
    {
        Task<string> line = server.StandardOutput.ReadLineAsync();
        if (!line.Wait(8000) || line.Result == null)
            throw new IOException("The local file inbox is not responding.");
        var reply = Json.Deserialize<Dictionary<string, object>>(line.Result);
        object error;
        if (reply.TryGetValue("error", out error)) throw new IOException((string)error);
        return reply;
    }

    private static Form CreateWindow(Process server, string url, string[] initialFiles)
    {
        var form = new Form {
            Text = "ByteOS File Drop", ClientSize = new Size(500, 286),
            StartPosition = FormStartPosition.CenterScreen, FormBorderStyle = FormBorderStyle.FixedDialog,
            MaximizeBox = false, AutoScaleMode = AutoScaleMode.Dpi,
            BackColor = Color.FromArgb(26, 21, 37), ForeColor = Color.White,
            Font = new Font("Segoe UI", 10)
        };
        var drop = new Label {
            Text = "Drop files here", Bounds = new Rectangle(16, 16, 468, 99),
            TextAlign = ContentAlignment.MiddleCenter, BackColor = Color.FromArgb(0, 111, 101),
            Font = new Font("Segoe UI", 20), AllowDrop = true
        };
        var choose = new Button {
            Text = "Choose files…", Bounds = new Rectangle(16, 125, 130, 34), ForeColor = Color.Black
        };
        var copy = new Button {
            Text = "Copy inbox address", Bounds = new Rectangle(156, 125, 164, 34), ForeColor = Color.Black
        };
        var status = new Label {
            Text = "No files waiting.", Bounds = new Rectangle(16, 167, 468, 38)
        };
        var address = new TextBox {
            Text = url, ReadOnly = true, Bounds = new Rectangle(16, 207, 468, 25),
            AccessibleName = "ByteOS inbox address"
        };
        var instructions = new Label {
            Text = "In ByteOS, open Files or visit this address in Firefox. Refresh the inbox to see new files.",
            Bounds = new Rectangle(16, 240, 468, 40)
        };
        form.Controls.AddRange(new Control[] { drop, choose, copy, status, address, instructions });

        Action<string[]> addFiles = files => {
            try
            {
                string selection = Json.Serialize(files);
                server.StandardInput.WriteLine(Convert.ToBase64String(Encoding.UTF8.GetBytes(selection)));
                server.StandardInput.Flush();
                var reply = ReadReply(server);
                var skipped = (IList)reply["skipped"];
                status.Text = reply["total"] + " file(s) waiting. " + (skipped.Count == 0
                    ? "Refresh ByteOS Files to see them." : "Folders and unavailable files were skipped.");
            }
            catch (Exception e) { status.Text = e.Message; }
        };
        form.AllowDrop = true;
        foreach (Control target in new Control[] { form, drop })
        {
            target.DragEnter += (sender, e) => {
                if (e.Data.GetDataPresent(DataFormats.FileDrop)) e.Effect = DragDropEffects.Copy;
            };
            target.DragDrop += (sender, e) => {
                var files = e.Data.GetData(DataFormats.FileDrop) as string[];
                if (files != null) addFiles(files);
            };
        }
        choose.Click += (sender, e) => {
            using (var dialog = new OpenFileDialog { Multiselect = true, Title = "Choose files for ByteOS" })
                if (dialog.ShowDialog(form) == DialogResult.OK) addFiles(dialog.FileNames);
        };
        copy.Click += (sender, e) => {
            try { Clipboard.SetText(url); status.Text = "Inbox address copied."; }
            catch (Exception e2) { status.Text = e2.Message; }
        };
        if (initialFiles.Length > 0) form.Shown += (sender, e) => addFiles(initialFiles);
        return form;
    }
}
