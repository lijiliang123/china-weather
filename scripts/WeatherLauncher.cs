using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace ChinaWeatherLauncher
{
    internal static class NativeMethods
    {
        [DllImport("user32.dll")]
        internal static extern bool SetProcessDPIAware();
    }

    internal sealed class ServerManager
    {
        private const string Host = "127.0.0.1";
        private readonly string _projectDir;
        private readonly string _pidFile;
        private int _port;
        private Process _serverProcess;
        private readonly object _lockObj = new object();

        public ServerManager(string projectDir, int port)
        {
            _projectDir = projectDir;
            _port = port;
            _pidFile = Path.Combine(Path.Combine(projectDir, ".tmp"), "launcher_server.pid");
        }

        public int Port
        {
            get { return _port; }
            set { _port = value; }
        }

        public string ProjectDir
        {
            get { return _projectDir; }
        }

        public string BaseUrl
        {
            get { return string.Format("http://{0}:{1}/", Host, _port); }
        }

        public string DocsUrl
        {
            get { return string.Format("http://{0}:{1}/docs", Host, _port); }
        }

        public bool IsPortListening()
        {
            try
            {
                using (TcpClient client = new TcpClient())
                {
                    IAsyncResult result = client.BeginConnect(Host, _port, null, null);
                    bool success = result.AsyncWaitHandle.WaitOne(TimeSpan.FromMilliseconds(300));
                    if (!success)
                    {
                        return false;
                    }
                    client.EndConnect(result);
                    return true;
                }
            }
            catch
            {
                return false;
            }
        }

        public bool HasManagedProcessRunning()
        {
            lock (_lockObj)
            {
                if (_serverProcess != null)
                {
                    try
                    {
                        if (!_serverProcess.HasExited)
                        {
                            return true;
                        }
                    }
                    catch
                    {
                    }
                    _serverProcess = null;
                }
            }

            Process saved = TryLoadManagedProcessFromPidFile();
            if (saved != null)
            {
                lock (_lockObj)
                {
                    _serverProcess = saved;
                }
                return true;
            }
            return false;
        }

        public bool Start(Action<string> log, out string error, bool redirectOutput)
        {
            error = "";
            string runPy = Path.Combine(_projectDir, "run.py");
            if (!File.Exists(runPy))
            {
                error = "未找到 run.py，请将本程序放在项目根目录运行。";
                return false;
            }

            if (HasManagedProcessRunning() && IsPortListening())
            {
                log(string.Format("FastAPI 天气服务已在运行：{0}", BaseUrl));
                return true;
            }

            if (IsPortListening())
            {
                error = string.Format("端口 {0} 已被其他程序占用，请更换端口或先释放。", _port);
                return false;
            }

            try
            {
                ProcessStartInfo psi = BuildPythonStartInfo(
                    string.Format("run.py --host {0} --port {1}", Host, _port),
                    redirectOutput
                );
                Process proc = new Process();
                proc.StartInfo = psi;
                proc.EnableRaisingEvents = true;
                if (redirectOutput)
                {
                    proc.OutputDataReceived += delegate(object s, DataReceivedEventArgs e)
                    {
                        if (!string.IsNullOrEmpty(e.Data))
                        {
                            log("[服务] " + e.Data);
                        }
                    };
                    proc.ErrorDataReceived += delegate(object s, DataReceivedEventArgs e)
                    {
                        if (!string.IsNullOrEmpty(e.Data))
                        {
                            log("[Uvicorn] " + e.Data);
                        }
                    };
                }

                if (!proc.Start())
                {
                    error = "无法启动 python 进程，请确认系统已安装 Python 并加入 PATH。";
                    return false;
                }
                if (redirectOutput)
                {
                    proc.BeginOutputReadLine();
                    proc.BeginErrorReadLine();
                }

                lock (_lockObj)
                {
                    _serverProcess = proc;
                }
                SavePidFile(proc);

                // Uvicorn 首次加载 FastAPI 约需 1--3 秒，最多等待 8 秒
                for (int i = 0; i < 40; i++)
                {
                    if (proc.HasExited)
                    {
                        ClearPidFile();
                        error = string.Format("服务启动后异常退出（退出码：{0}）。", proc.ExitCode);
                        return false;
                    }
                    if (IsPortListening())
                    {
                        log(string.Format("FastAPI 服务已启动（PID={0}）：{1}", proc.Id, BaseUrl));
                        return true;
                    }
                    Thread.Sleep(200);
                }

                error = string.Format("等待端口 {0} 就绪超时，请检查下方日志。", _port);
                return false;
            }
            catch (Exception ex)
            {
                error = "启动失败：" + ex.Message;
                return false;
            }
        }

        public bool Stop(Action<string> log, out string message)
        {
            message = "";
            Process target = null;
            lock (_lockObj)
            {
                target = _serverProcess;
                _serverProcess = null;
            }
            if (target == null)
            {
                target = TryLoadManagedProcessFromPidFile();
            }

            if (target == null)
            {
                ClearPidFile();
                if (IsPortListening())
                {
                    message = string.Format("端口 {0} 正在运行非本控制台启动的服务，为防误杀未强制终止。", _port);
                    return false;
                }
                message = "服务当前未运行。";
                return true;
            }

            try
            {
                int pid = target.Id;
                if (!target.HasExited)
                {
                    target.Kill();
                    target.WaitForExit(3000);
                }
                ClearPidFile();
                message = string.Format("已停止 FastAPI 天气服务（PID={0}）。", pid);
                log(message);
                return true;
            }
            catch (Exception ex)
            {
                ClearPidFile();
                message = "停止服务时出现异常：" + ex.Message;
                return false;
            }
        }

        private ProcessStartInfo BuildPythonStartInfo(string arguments, bool redirectOutput)
        {
            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = "python";
            psi.Arguments = arguments;
            psi.WorkingDirectory = _projectDir;
            if (redirectOutput)
            {
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                psi.EnvironmentVariables["PYTHONUTF8"] = "1";
                psi.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                psi.StandardOutputEncoding = Encoding.UTF8;
                psi.StandardErrorEncoding = Encoding.UTF8;
            }
            else
            {
                psi.UseShellExecute = true;
                psi.WindowStyle = ProcessWindowStyle.Hidden;
            }
            return psi;
        }

        private void SavePidFile(Process proc)
        {
            try
            {
                string dir = Path.GetDirectoryName(_pidFile);
                if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir))
                {
                    Directory.CreateDirectory(dir);
                }
                string content = string.Format("{0}|{1}|{2}", proc.Id, proc.StartTime.ToUniversalTime().Ticks, _port);
                File.WriteAllText(_pidFile, content, Encoding.UTF8);
            }
            catch
            {
            }
        }

        private void ClearPidFile()
        {
            try
            {
                if (File.Exists(_pidFile))
                {
                    File.Delete(_pidFile);
                }
            }
            catch
            {
            }
        }

        private Process TryLoadManagedProcessFromPidFile()
        {
            try
            {
                if (!File.Exists(_pidFile))
                {
                    return null;
                }
                string raw = File.ReadAllText(_pidFile, Encoding.UTF8).Trim();
                string[] parts = raw.Split('|');
                if (parts.Length < 2)
                {
                    return null;
                }
                int pid;
                long startTicks;
                if (!int.TryParse(parts[0], out pid) || !long.TryParse(parts[1], out startTicks))
                {
                    return null;
                }
                Process proc = Process.GetProcessById(pid);
                if (proc.HasExited)
                {
                    ClearPidFile();
                    return null;
                }
                string pname = (proc.ProcessName ?? "").ToLowerInvariant();
                if (!pname.Contains("python"))
                {
                    ClearPidFile();
                    return null;
                }
                long actualTicks = proc.StartTime.ToUniversalTime().Ticks;
                if (Math.Abs(actualTicks - startTicks) > TimeSpan.FromSeconds(2).Ticks)
                {
                    ClearPidFile();
                    return null;
                }
                return proc;
            }
            catch
            {
                ClearPidFile();
                return null;
            }
        }
    }

    internal sealed class LauncherForm : Form
    {
        private readonly ServerManager _manager;
        private readonly Label _lblStatusDot;
        private readonly Label _lblStatusText;
        private readonly LinkLabel _lnkUrl;
        private readonly NumericUpDown _numPort;
        private readonly Button _btnStart;
        private readonly Button _btnStop;
        private readonly Button _btnOpen;
        private readonly Button _btnDocs;
        private readonly TextBox _txtLog;
        private readonly System.Windows.Forms.Timer _statusTimer;

        public LauncherForm(ServerManager manager)
        {
            _manager = manager;

            Text = "全国省会天气预报 · 本地控制台";
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(640, 450);
            MinimumSize = new Size(600, 410);
            BackColor = Color.FromArgb(243, 246, 251);
            Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Regular);

            // 顶部卡片（先定宽再加右对齐控件，确保 Anchor.Right 定位准确）
            Panel headerPanel = new Panel();
            headerPanel.Width = 640;
            headerPanel.Height = 110;
            headerPanel.Dock = DockStyle.Top;
            headerPanel.BackColor = Color.White;
            headerPanel.Padding = new Padding(20, 14, 20, 12);

            Label lblTitle = new Label();
            lblTitle.Text = "全国省会天气预报";
            lblTitle.Font = new Font("Microsoft YaHei UI", 15f, FontStyle.Bold);
            lblTitle.ForeColor = Color.FromArgb(15, 23, 42);
            lblTitle.Location = new Point(20, 14);
            lblTitle.AutoSize = true;

            Label lblSub = new Label();
            lblSub.Text = "FastAPI + 轻量原生前端 · 全国 34 城实时与未来 3 天预报";
            lblSub.Font = new Font("Microsoft YaHei UI", 8.8f, FontStyle.Regular);
            lblSub.ForeColor = Color.FromArgb(100, 116, 139);
            lblSub.Location = new Point(21, 45);
            lblSub.AutoSize = true;

            _lblStatusDot = new Label();
            _lblStatusDot.Text = "●";
            _lblStatusDot.Font = new Font("Microsoft YaHei UI", 11f, FontStyle.Bold);
            _lblStatusDot.Location = new Point(20, 74);
            _lblStatusDot.AutoSize = true;

            _lblStatusText = new Label();
            _lblStatusText.Text = "状态检测中...";
            _lblStatusText.Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Bold);
            _lblStatusText.Location = new Point(42, 76);
            _lblStatusText.AutoSize = true;

            _lnkUrl = new LinkLabel();
            _lnkUrl.Text = _manager.BaseUrl;
            _lnkUrl.Font = new Font("Consolas", 9.5f, FontStyle.Regular);
            _lnkUrl.LinkColor = Color.FromArgb(2, 132, 199);
            _lnkUrl.ActiveLinkColor = Color.FromArgb(15, 118, 110);
            _lnkUrl.Location = new Point(175, 77);
            _lnkUrl.AutoSize = true;
            _lnkUrl.LinkClicked += delegate { OpenUrl(_manager.BaseUrl); };

            Label lblPort = new Label();
            lblPort.Text = "端口：";
            lblPort.ForeColor = Color.FromArgb(71, 85, 105);
            lblPort.Location = new Point(494, 76);
            lblPort.AutoSize = true;
            lblPort.Anchor = AnchorStyles.Top | AnchorStyles.Right;

            _numPort = new NumericUpDown();
            _numPort.Minimum = 1024;
            _numPort.Maximum = 65535;
            _numPort.Value = _manager.Port;
            _numPort.Width = 76;
            _numPort.Location = new Point(544, 73);
            _numPort.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            _numPort.ValueChanged += delegate
            {
                _manager.Port = (int)_numPort.Value;
                _lnkUrl.Text = _manager.BaseUrl;
                RefreshStatus();
            };

            Panel divider = new Panel();
            divider.Dock = DockStyle.Bottom;
            divider.Height = 1;
            divider.BackColor = Color.FromArgb(226, 232, 240);

            headerPanel.Controls.Add(lblTitle);
            headerPanel.Controls.Add(lblSub);
            headerPanel.Controls.Add(_lblStatusDot);
            headerPanel.Controls.Add(_lblStatusText);
            headerPanel.Controls.Add(_lnkUrl);
            headerPanel.Controls.Add(lblPort);
            headerPanel.Controls.Add(_numPort);
            headerPanel.Controls.Add(divider);

            // 按钮区
            Panel actionPanel = new Panel();
            actionPanel.Dock = DockStyle.Top;
            actionPanel.Height = 68;
            actionPanel.Padding = new Padding(20, 14, 20, 10);

            _btnStart = CreateButton("启动服务", Color.FromArgb(2, 132, 199), Color.White, 20, 15, 132);
            _btnStart.Click += delegate { HandleStart(); };

            _btnStop = CreateButton("停止服务", Color.FromArgb(220, 38, 38), Color.White, 164, 15, 132);
            _btnStop.Click += delegate { HandleStop(); };

            _btnOpen = CreateButton("打开网页", Color.FromArgb(15, 118, 110), Color.White, 308, 15, 132);
            _btnOpen.Click += delegate { HandleOpenOrStart(_manager.BaseUrl); };

            _btnDocs = CreateButton("接口文档 /docs", Color.FromArgb(79, 70, 229), Color.White, 452, 15, 168);
            _btnDocs.Click += delegate { HandleOpenOrStart(_manager.DocsUrl); };

            actionPanel.Controls.Add(_btnStart);
            actionPanel.Controls.Add(_btnStop);
            actionPanel.Controls.Add(_btnOpen);
            actionPanel.Controls.Add(_btnDocs);

            // 日志标题栏
            Panel logHeader = new Panel();
            logHeader.Width = 640;
            logHeader.Height = 28;
            logHeader.Dock = DockStyle.Top;
            logHeader.Padding = new Padding(20, 2, 20, 2);

            Label lblLog = new Label();
            lblLog.Text = "运行日志";
            lblLog.ForeColor = Color.FromArgb(71, 85, 105);
            lblLog.Font = new Font("Microsoft YaHei UI", 9f, FontStyle.Bold);
            lblLog.Location = new Point(20, 4);
            lblLog.AutoSize = true;

            LinkLabel lnkClear = new LinkLabel();
            lnkClear.Text = "清空日志";
            lnkClear.LinkColor = Color.FromArgb(100, 116, 139);
            lnkClear.Location = new Point(558, 4);
            lnkClear.AutoSize = true;
            lnkClear.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            lnkClear.LinkClicked += delegate { _txtLog.Clear(); };

            logHeader.Controls.Add(lblLog);
            logHeader.Controls.Add(lnkClear);

            // 日志正文区
            Panel logContainer = new Panel();
            logContainer.Dock = DockStyle.Fill;
            logContainer.Padding = new Padding(20, 4, 20, 18);

            _txtLog = new TextBox();
            _txtLog.Dock = DockStyle.Fill;
            _txtLog.Multiline = true;
            _txtLog.ReadOnly = true;
            _txtLog.ScrollBars = ScrollBars.Vertical;
            _txtLog.BackColor = Color.FromArgb(15, 23, 42);
            _txtLog.ForeColor = Color.FromArgb(226, 232, 240);
            _txtLog.Font = new Font("Consolas", 9.5f, FontStyle.Regular);
            _txtLog.BorderStyle = BorderStyle.FixedSingle;

            logContainer.Controls.Add(_txtLog);

            Controls.Add(logContainer);
            Controls.Add(logHeader);
            Controls.Add(actionPanel);
            Controls.Add(headerPanel);

            _statusTimer = new System.Windows.Forms.Timer();
            _statusTimer.Interval = 1500;
            _statusTimer.Tick += delegate { RefreshStatus(); };
            _statusTimer.Start();

            FormClosing += OnFormClosing;
            Shown += delegate
            {
                AppendLog(string.Format("项目目录：{0}", _manager.ProjectDir));
                RefreshStatus();
            };
        }

        private static Button CreateButton(string text, Color bg, Color fg, int x, int y, int width)
        {
            Button btn = new Button();
            btn.Text = text;
            btn.BackColor = bg;
            btn.ForeColor = fg;
            btn.FlatStyle = FlatStyle.Flat;
            btn.FlatAppearance.BorderSize = 0;
            btn.Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Bold);
            btn.Location = new Point(x, y);
            btn.Size = new Size(width, 38);
            btn.Cursor = Cursors.Hand;
            return btn;
        }

        private void AppendLog(string text)
        {
            if (IsDisposed)
            {
                return;
            }
            if (InvokeRequired)
            {
                try
                {
                    BeginInvoke(new Action<string>(AppendLog), text);
                }
                catch
                {
                }
                return;
            }
            string line = string.Format("[{0}] {1}{2}", DateTime.Now.ToString("HH:mm:ss"), text, Environment.NewLine);
            _txtLog.AppendText(line);
        }

        private void RefreshStatus()
        {
            bool managed = _manager.HasManagedProcessRunning();
            bool listening = _manager.IsPortListening();

            if (listening)
            {
                _lblStatusDot.ForeColor = Color.FromArgb(21, 128, 61);
                _lblStatusText.ForeColor = Color.FromArgb(21, 128, 61);
                _lblStatusText.Text = managed ? "服务运行中" : "端口已监听（外部）";
            }
            else
            {
                _lblStatusDot.ForeColor = Color.FromArgb(148, 163, 184);
                _lblStatusText.ForeColor = Color.FromArgb(100, 116, 139);
                _lblStatusText.Text = "服务已停止";
            }

            _btnStart.Enabled = !listening;
            _btnStart.BackColor = _btnStart.Enabled ? Color.FromArgb(2, 132, 199) : Color.FromArgb(203, 213, 225);
            _btnStop.Enabled = managed;
            _btnStop.BackColor = _btnStop.Enabled ? Color.FromArgb(220, 38, 38) : Color.FromArgb(203, 213, 225);
            _numPort.Enabled = !managed;
        }

        private void HandleStart()
        {
            _btnStart.Enabled = false;
            ThreadPool.QueueUserWorkItem(delegate
            {
                string err;
                bool ok = _manager.Start(AppendLog, out err, true);
                if (!ok && !string.IsNullOrEmpty(err))
                {
                    AppendLog("错误：" + err);
                }
                SafeRefresh();
            });
        }

        private void HandleStop()
        {
            string msg;
            bool ok = _manager.Stop(AppendLog, out msg);
            if (!ok && !string.IsNullOrEmpty(msg))
            {
                AppendLog("提示：" + msg);
            }
            RefreshStatus();
        }

        private void HandleOpenOrStart(string targetUrl)
        {
            if (_manager.IsPortListening())
            {
                OpenUrl(targetUrl);
                return;
            }
            AppendLog("服务尚未启动，正在自动拉起 FastAPI 并打开页面...");
            ThreadPool.QueueUserWorkItem(delegate
            {
                string err;
                bool ok = _manager.Start(AppendLog, out err, true);
                SafeRefresh();
                if (ok)
                {
                    OpenUrl(targetUrl);
                }
                else if (!string.IsNullOrEmpty(err))
                {
                    AppendLog("错误：" + err);
                }
            });
        }

        private void OpenUrl(string url)
        {
            try
            {
                Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
            }
            catch (Exception ex)
            {
                AppendLog("无法打开浏览器：" + ex.Message);
            }
        }

        private void SafeRefresh()
        {
            if (!IsDisposed)
            {
                try
                {
                    BeginInvoke(new Action(RefreshStatus));
                }
                catch
                {
                }
            }
        }

        private void OnFormClosing(object sender, FormClosingEventArgs e)
        {
            if (!_manager.HasManagedProcessRunning())
            {
                return;
            }
            DialogResult ans = MessageBox.Show(
                "天气预报 FastAPI 服务仍在运行，关闭控制台时是否同时停止服务？\n\n选择「是」：停止服务并退出\n选择「否」：保持服务在后台运行\n选择「取消」：返回控制台",
                "退出确认",
                MessageBoxButtons.YesNoCancel,
                MessageBoxIcon.Question
            );
            if (ans == DialogResult.Cancel)
            {
                e.Cancel = true;
                return;
            }
            if (ans == DialogResult.Yes)
            {
                string msg;
                _manager.Stop(delegate { }, out msg);
            }
        }
    }

    internal static class Program
    {
        private static string FindProjectDir()
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            if (File.Exists(Path.Combine(baseDir, "run.py")))
            {
                return baseDir;
            }
            DirectoryInfo parent = Directory.GetParent(baseDir);
            if (parent != null && File.Exists(Path.Combine(parent.FullName, "run.py")))
            {
                return parent.FullName;
            }
            return baseDir;
        }

        [STAThread]
        private static int Main(string[] args)
        {
            try
            {
                NativeMethods.SetProcessDPIAware();
            }
            catch
            {
            }

            string projectDir = FindProjectDir();
            int port = 8000;
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == "--port")
                {
                    int parsed;
                    if (int.TryParse(args[i + 1], out parsed) && parsed >= 1024 && parsed <= 65535)
                    {
                        port = parsed;
                    }
                }
            }

            ServerManager manager = new ServerManager(projectDir, port);

            foreach (string arg in args)
            {
                if (arg == "--start")
                {
                    string err;
                    bool ok = manager.Start(delegate { }, out err, false);
                    return ok ? 0 : 1;
                }
                if (arg == "--stop")
                {
                    string msg;
                    bool ok = manager.Stop(delegate { }, out msg);
                    return ok ? 0 : 1;
                }
                if (arg == "--status")
                {
                    return manager.IsPortListening() ? 0 : 3;
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new LauncherForm(manager));
            return 0;
        }
    }
}
