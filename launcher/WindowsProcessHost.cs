using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

// Job membership is assigned while each root is suspended, before it can spawn children.
// Descendants inherit membership. No process-name or port-based termination is used.
public sealed class CreditLensProcessHost : IDisposable {
    IntPtr job;
    readonly EventWaitHandle request, completed, failed;
    volatile bool reading = true;
    Thread keyboard;
    Handler controlHandler;
    bool handlerInstalled;
    public bool StopRequested { get { return request.WaitOne(0); } }
    public uint ActiveProcesses { get { return Count(job); } }
    delegate bool Handler(uint kind);

    public CreditLensProcessHost(string name) {
        job = CreateJobObject(IntPtr.Zero, name + "-job-v2");
        int error = Marshal.GetLastWin32Error();
        if (job == IntPtr.Zero) throw new Win32Exception(error);
        if (error == 183) { CloseHandle(job); job = IntPtr.Zero; throw new Exception("A CreditLens launcher already owns this workspace."); }
        try {
            var limits = new ExtendedLimits();
            limits.Basic.LimitFlags = 0x2000; // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            int size = Marshal.SizeOf(limits);
            IntPtr buffer = Marshal.AllocHGlobal(size);
            try {
                Marshal.StructureToPtr(limits, buffer, false);
                if (!SetInformationJobObject(job, 9, buffer, (uint)size)) throw new Win32Exception();
            } finally { Marshal.FreeHGlobal(buffer); }
            request = new EventWaitHandle(false, EventResetMode.ManualReset, name + "-request-v2");
            completed = new EventWaitHandle(false, EventResetMode.ManualReset, name + "-completed-v2");
            failed = new EventWaitHandle(false, EventResetMode.ManualReset, name + "-failed-v2");
        } catch { CloseHandle(job); job = IntPtr.Zero; throw; }
    }
    public Process Start(string executable, string arguments, string directory) {
        var startup = new StartupInfo();
        startup.cb = Marshal.SizeOf(startup);
        ProcessInfo info;
        var command = new StringBuilder("\"" + executable + "\" " + arguments);
        if (!CreateProcess(executable, command, IntPtr.Zero, IntPtr.Zero, false,
            0x08000004, IntPtr.Zero, directory, ref startup, out info)) throw new Win32Exception(); // NO_WINDOW | SUSPENDED
        try {
            if (!AssignProcessToJobObject(job, info.process)) throw new Win32Exception();
            var process = Process.GetProcessById((int)info.processId);
            var retainedHandle = process.Handle;
            if (ResumeThread(info.thread) == UInt32.MaxValue) throw new Win32Exception();
            return process;
        } catch {
            TerminateProcess(info.process, 1);
            throw;
        } finally { CloseHandle(info.thread); CloseHandle(info.process); }
    }
    public void StartKeyboard() {
        // PowerShell never reads the console in its shutdown loop. A blocked console
        // reader cannot block -Stop, job termination, or the completion handshake.
        controlHandler = delegate(uint kind) {
            if (kind == 0 || kind == 1) { request.Set(); return true; }
            return false;
        };
        handlerInstalled = SetConsoleCtrlHandler(controlHandler, true);
        keyboard = new Thread(delegate() {
            IntPtr input = CreateFile("CONIN$", 0xC0000000, 3, IntPtr.Zero, 3, 0, IntPtr.Zero);
            if (input == new IntPtr(-1)) return; // No attached console; -Stop remains available.
            uint previousMode = 0;
            bool restoreMode = GetConsoleMode(input, out previousMode);
            try {
                // Disable Quick Edit selection pauses; preserve other input settings.
                if (restoreMode) SetConsoleMode(input, (previousMode | 0x80) & ~0x40u);
                while (reading) {
                    InputRecord record;
                    uint count;
                    if (!PeekConsoleInput(input, out record, 1, out count)) return;
                    if (count != 0 && ReadConsoleInput(input, out record, 1, out count) &&
                        count != 0 && record.Kind == 1 && record.Key.Down != 0) {
                        if (record.Key.VirtualKey == 0x51 || (record.Key.VirtualKey == 0x43 &&
                            (record.Key.ControlState & 0xC) != 0)) { request.Set(); return; }
                    }
                    Thread.Sleep(50);
                }
            } catch (InvalidOperationException) { }
            finally {
                if (restoreMode) SetConsoleMode(input, previousMode);
                CloseHandle(input);
            }
        });
        keyboard.IsBackground = true;
        keyboard.Start();
    }
    public bool WaitForStop(int milliseconds) { return request.WaitOne(milliseconds); }
    public void KillAndWait(int milliseconds) {
        Kill(job);
        WaitEmpty(job, milliseconds);
    }
    public void Complete(bool success) { if (success) completed.Set(); else failed.Set(); }
    public static void Stop(string name, int milliseconds) {
        IntPtr target = OpenJobObject(0x0004 | 0x0008, false, name + "-job-v2"); // QUERY | TERMINATE
        if (target == IntPtr.Zero) throw new Exception("No active v2 CreditLens launcher found for this folder/session. An older launcher must be stopped separately; no unrelated processes were terminated.");
        try {
            using (var stop = EventWaitHandle.OpenExisting(name + "-request-v2"))
            using (var done = EventWaitHandle.OpenExisting(name + "-completed-v2"))
            using (var failure = EventWaitHandle.OpenExisting(name + "-failed-v2")) {
                var timer = Stopwatch.StartNew();
                stop.Set();
                // External termination works even if the launcher's console/runspace is blocked.
                Kill(target);
                WaitEmpty(target, milliseconds);
                int remaining = Math.Max(0, milliseconds - (int)timer.ElapsedMilliseconds);
                int result = WaitHandle.WaitAny(new WaitHandle[] { done, failure }, remaining);
                if (result == 1) throw new Exception("The launcher reported a cleanup failure. Check its terminal/logs. Owned job process count: " + Count(target));
                if (result == WaitHandle.WaitTimeout) throw new Exception("Owned services exited, but the launcher did not acknowledge shutdown before the timeout. No shutdown success was confirmed.");
                if (Count(target) != 0) throw new Exception("Launcher acknowledged shutdown but owned processes remain.");
            }
        } finally { CloseHandle(target); }
    }
    static void Kill(IntPtr target) {
        if (!TerminateJobObject(target, 0)) throw new Win32Exception(Marshal.GetLastWin32Error(), "Cannot terminate the launcher-owned Windows job");
    }
    static uint Count(IntPtr target) {
        Accounting accounting;
        if (!QueryInformationJobObject(target, 1, out accounting, (uint)Marshal.SizeOf(typeof(Accounting)), IntPtr.Zero)) throw new Win32Exception();
        return accounting.ActiveProcesses;
    }
    static void WaitEmpty(IntPtr target, int milliseconds) {
        var timer = Stopwatch.StartNew();
        while (Count(target) != 0) {
            if (timer.ElapsedMilliseconds >= milliseconds) throw new Exception("Timed out waiting for launcher-owned processes to exit. Remaining: " + Count(target));
            Thread.Sleep(50);
        }
    }
    public void Dispose() {
        reading = false;
        if (keyboard != null) keyboard.Join(200);
        if (handlerInstalled) SetConsoleCtrlHandler(controlHandler, false);
        if (job != IntPtr.Zero) { CloseHandle(job); job = IntPtr.Zero; }
        if (request != null) request.Dispose();
        if (completed != null) completed.Dispose();
        if (failed != null) failed.Dispose();
    }
    [StructLayout(LayoutKind.Sequential)] struct KeyRecord {
        public int Down;
        public ushort Repeat, VirtualKey, Scan, Character;
        public uint ControlState;
    }
    [StructLayout(LayoutKind.Explicit, Size = 20)] struct InputRecord {
        [FieldOffset(0)] public ushort Kind;
        [FieldOffset(4)] public KeyRecord Key;
    }
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateFile(string name, uint access, uint share, IntPtr attributes, uint creation, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool GetConsoleMode(IntPtr input, out uint mode);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetConsoleMode(IntPtr input, uint mode);
    [DllImport("kernel32.dll", EntryPoint = "PeekConsoleInputW", SetLastError = true)] static extern bool PeekConsoleInput(IntPtr input, out InputRecord record, uint size, out uint count);
    [DllImport("kernel32.dll", EntryPoint = "ReadConsoleInputW", SetLastError = true)] static extern bool ReadConsoleInput(IntPtr input, out InputRecord record, uint size, out uint count);
    [StructLayout(LayoutKind.Sequential)] struct BasicLimits {
        public long ProcessTime, JobTime;
        public uint LimitFlags;
        public UIntPtr Minimum, Maximum;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint Priority, Scheduling;
    }
    [StructLayout(LayoutKind.Sequential)] struct IoCounters { public ulong ReadOps, WriteOps, OtherOps, ReadBytes, WriteBytes, OtherBytes; }
    [StructLayout(LayoutKind.Sequential)] struct ExtendedLimits {
        public BasicLimits Basic;
        public IoCounters Io;
        public UIntPtr ProcessMemory, JobMemory, PeakProcessMemory, PeakJobMemory;
    }
    [StructLayout(LayoutKind.Sequential)] struct Accounting {
        public long User, Kernel, PeriodUser, PeriodKernel;
        public uint Faults, TotalProcesses, ActiveProcesses, Terminated;
    }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct StartupInfo {
        public int cb;
        public string reserved, desktop, title;
        public uint x, y, xSize, ySize, xChars, yChars, fill, flags;
        public ushort show, reservedSize;
        public IntPtr reservedPointer, input, output, error;
    }
    [StructLayout(LayoutKind.Sequential)] struct ProcessInfo { public IntPtr process, thread; public uint processId, threadId; }
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateJobObject(IntPtr attributes, string name);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr OpenJobObject(uint access, bool inherit, string name);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetInformationJobObject(IntPtr handle, int kind, IntPtr info, uint size);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool AssignProcessToJobObject(IntPtr handle, IntPtr process);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool TerminateJobObject(IntPtr handle, uint code);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool QueryInformationJobObject(IntPtr handle, int kind, out Accounting info, uint size, IntPtr length);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool TerminateProcess(IntPtr process, uint code);
    [DllImport("kernel32.dll", SetLastError = true)] static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool CreateProcess(string app, StringBuilder command, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string directory, ref StartupInfo startup, out ProcessInfo info);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetConsoleCtrlHandler(Handler handler, bool add);
}
