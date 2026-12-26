import ctypes, os, re, shutil, subprocess, sys, threading, time, winreg
from http.server import ThreadingHTTPServer
import guard

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.environ["ProgramData"], "FocusLook")
APP = os.path.join(os.environ["ProgramFiles"], "FocusLook")
HOSTS = os.path.join(os.environ["SystemRoot"], "System32", "drivers", "etc", "hosts")
PYW = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
QUOTE = "Before you quit, remember why you started."
BROWSERS = [r"SOFTWARE\Policies\Google\Chrome", r"SOFTWARE\Policies\Microsoft\Edge",
            r"SOFTWARE\Policies\BraveSoftware\Brave"]
FIREFOX = r"SOFTWARE\Policies\Mozilla\Firefox\WebsiteFilter"
NOWIN = 0x08000000

def read(name):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""

def until():
    try:
        return float(read("until"))
    except ValueError:
        return 0

def save(name, text):
    guard.write(os.path.join(DATA, name), text)

def delete_key(path):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            subs = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        for s in subs:
            delete_key(path + "\\" + s)
        winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, path)
    except FileNotFoundError:
        pass

def set_list(path, items):
    delete_key(path)
    if items:
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            for i, v in enumerate(items, 1):
                winreg.SetValueEx(k, str(i), 0, winreg.REG_SZ, v)

def policies(locked):
    p = guard.chromium_policy(locked)
    p.pop("ExtensionSettings", None)
    p.setdefault("URLAllowlist", [])
    for root in BROWSERS:
        for name, value in p.items():
            if isinstance(value, list):
                set_list(root + "\\" + name, value)
            else:
                kind = winreg.REG_SZ if isinstance(value, str) else winreg.REG_DWORD
                with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, root) as k:
                    winreg.SetValueEx(k, name, 0, kind, value)
    web = guard.firefox_policy(locked)["policies"]["WebsiteFilter"]
    set_list(FIREFOX + r"\Block", web["Block"])
    set_list(FIREFOX + r"\Exceptions", web.get("Exceptions", []))

def hosts(on):
    with open(HOSTS, encoding="utf-8", errors="surrogateescape") as f:
        old = f.read()
    new = guard.hosts_text(old, on)
    if new != old:
        with open(HOSTS, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(new)

def apply():
    locked = time.time() < until()
    policies(locked)
    hosts(True)
    if locked:
        for exe in ("tor.exe", "opera.exe", "vivaldi.exe"):
            subprocess.run(["taskkill", "/F", "/IM", exe], capture_output=True, creationflags=NOWIN)

def ps(script):
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)

def install():
    if not sys.executable.lower().startswith(os.environ["ProgramFiles"].lower()):
        sys.exit("Install Python for ALL USERS (into Program Files), then run install.bat again.")
    os.makedirs(APP, exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    for n in ("focuslook_win.py", "guard.py", "ui.py", "player.py", "logo.png"):
        shutil.copy(os.path.join(HERE, n), APP)
    script = os.path.join(APP, "focuslook_win.py")
    ps(f"""$a = New-ScheduledTaskAction -Execute '{PYW}' -Argument '-X utf8 -B "{script}" check'
$t = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName FocusLook -Action $a -Trigger $t -Settings $s -User SYSTEM -RunLevel Highest -Force
$l = (New-Object -ComObject WScript.Shell).CreateShortcut("$env:PUBLIC\\Desktop\\FocusLook.lnk")
$l.TargetPath = '{PYW}'; $l.Arguments = '-X utf8 -B "{script}"'; $l.Save()""")
    apply()
    print("Installed. Restart your browsers.")

def uninstall():
    if time.time() < until():
        sys.exit("Locked. Try again after the lock ends.")
    ps("Unregister-ScheduledTask -TaskName FocusLook -Confirm:$false; Remove-Item \"$env:PUBLIC\\Desktop\\FocusLook.lnk\"")
    names = [n for n in guard.chromium_policy(True) if n not in ("ExtensionSettings", "3rdparty")]
    for root in BROWSERS:
        for n in names:
            delete_key(root + "\\" + n)
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, n)
            except FileNotFoundError:
                pass
    delete_key(FIREFOX)
    hosts(False)
    print("Removed.")

def lock(hours, ids):
    if not 0 < hours <= 24:
        return
    if time.time() >= until():
        save("videos", " ".join(v for v in ids if re.fullmatch(r"[\w-]{11}", v)))
    save("until", str(max(until(), time.time() + hours * 3600)))
    apply()
    subprocess.run(["taskkill", "/IM", "Code.exe"], capture_output=True, creationflags=NOWIN)

def open_url(url):
    try:
        os.startfile("chrome", arguments=url)
    except OSError:
        os.startfile(url)

def gui():
    import tkinter as tk
    from tkinter import messagebox
    from ui import handler
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8765), handler(read))
        threading.Thread(target=server.serve_forever, daemon=True).start()
    except OSError:
        pass
    BG, CARD, FG, BLUE = "#0f141c", "#181f2a", "#ffffff", "#2f6fe4"
    w = tk.Tk()
    w.title("FocusLook")
    w.geometry("720x640")
    w.configure(bg=BG)
    def text(t, size=11, color=FG):
        x = tk.Label(w, text=t, bg=BG, fg=color, font=("Segoe UI", size), wraplength=640)
        x.pack(pady=6)
        return x
    def button(parent, t, cmd):
        return tk.Button(parent, text=t, command=cmd, bg=BLUE, fg=FG, relief="flat",
                         font=("Segoe UI Semibold", 11), padx=16, pady=6)
    text(QUOTE, 20)
    clock = text("", 40)
    status = text("", 11, "#8b98ab")
    row = tk.Frame(w, bg=BG)
    row.pack(pady=8)
    spins = []
    for name, top, value in (("Hours", 23, 1), ("Minutes", 59, 0)):
        tk.Label(row, text=name, bg=BG, fg=FG).pack(side="left", padx=6)
        v = tk.StringVar(value=str(value))
        tk.Spinbox(row, from_=0, to=top, textvariable=v, width=4, font=("Segoe UI", 16)).pack(side="left")
        v.set(str(value))
        spins.append(v)
    text("Class links (optional, one YouTube link per line)")
    links = tk.Text(w, height=4, width=60, bg=CARD, fg=FG, insertbackground=FG, relief="flat")
    links.pack()
    def start():
        try:
            h, m = (int(v.get() or 0) for v in spins)
        except ValueError:
            h = m = 0
        hours = h + m / 60
        if not 0 < hours <= 24:
            return messagebox.showwarning("FocusLook", "Pick a time between 1 minute and 24 hours.")
        if not messagebox.askyesno("FocusLook", f"Lock for {h} hr {m} min? You can't undo this."):
            return
        ids = re.findall(r"(?:v=|youtu\.be/|live/)([\w-]{11})", links.get("1.0", "end"))
        args = subprocess.list2cmdline(["-X", "utf8", "-B", os.path.abspath(__file__), "lock", str(hours)] + ids)
        if ctypes.windll.shell32.ShellExecuteW(None, "runas", PYW, args, None, 0) <= 32:
            messagebox.showerror("FocusLook", "Could not lock. Permission was cancelled.")
    lockbtn = button(w, "Lock", start)
    lockbtn.pack(pady=12)
    bar = tk.Frame(w, bg=BG)
    bar.pack(pady=8)
    button(bar, "Search videos", lambda: open_url("http://127.0.0.1:8765")).pack(side="left", padx=6)
    button(bar, "Class", lambda: open_url("https://beginnertomaster.net/")).pack(side="left", padx=6)
    w.bind("<F11>", lambda e: w.attributes("-fullscreen", not w.attributes("-fullscreen")))
    def tick():
        left = max(0, int(until() - time.time()))
        clock.config(text=time.strftime("%H:%M:%S", time.gmtime(left)))
        status.config(text=time.strftime("Sites unlock at %I:%M %p", time.localtime(until())) if left else "Not locked")
        w.after(1000, tick)
    tick()
    w.mainloop()

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "install": install()
    elif cmd == "uninstall": uninstall()
    elif cmd == "check": apply()
    elif cmd == "lock": lock(float(sys.argv[2]), sys.argv[3:])
    else: gui()
