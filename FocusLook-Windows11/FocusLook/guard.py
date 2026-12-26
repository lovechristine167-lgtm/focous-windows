# root হিসেবে চলে: ব্রাউজার পলিসি, DNS, SafeSearch আর VPN ব্লক
import json, os, shutil, signal, subprocess

LOCKED = ["facebook.com", "fb.com", "fb.watch", "fb.me", "instagram.com",
          "youtube.com", "youtu.be", "youtube-nocookie.com", "tiktok.com", "x.com", "twitter.com", "reddit.com"]
CHAT = ["facebook.com/messages", "facebook.com/messenger_media", "facebook.com/login", "facebook.com/checkpoint",
        "facebook.com/api/graphql", "facebook.com/ajax", "edge-chat.facebook.com",
        "gateway.facebook.com", "web-chat-e2ee.facebook.com"]
# সবসময় বন্ধ (বাকি হাজারো সাইট ধরে ফ্যামিলি DNS)
PORN = ["pornhub.com", "xvideos.com", "xnxx.com", "xhamster.com", "redtube.com", "youporn.com",
        "spankbang.com", "eporner.com", "onlyfans.com", "chaturbate.com", "stripchat.com"]
# extension এর দোকান: এখান থেকে কিছু ইনস্টল হবে না
STORE = ["chromewebstore.google.com", "chrome.google.com/webstore", "microsoftedge.microsoft.com/addons"]
STORE_UPDATE = ["https://clients2.google.com/service/update2/crx",
                "https://edge.microsoft.com/extensionwebstorebase/v1/crx"]
# ওয়েব প্রক্সি: এগুলো দিয়ে ব্লক সাইট ঘুরে দেখা যায়
PROXY = ["translate.goog", "croxyproxy.com", "proxysite.com", "kproxy.com", "hide.me", "vpnbook.com", "torproject.org"]
QUERIES = [f"{site}/search?q={word}*" for site in ("google.com", "google.com.bd", "bing.com")
           for word in ("porn", "xxx", "xnxx", "xvideos", "xhamster")]
# এগুলো ব্রাউজার পলিসি মানে না, তাই চললেই বন্ধ করা হয়
BYPASS = "tor|obfs4proxy|lyrebird|opera|vivaldi-bin"
# ইনস্টল করা ব্রাউজারগুলোর জায়গা
BROWSER_DIRS = ("/opt/google/", "/opt/brave.com/", "/opt/microsoft/msedge", "/usr/lib/chromium", "/snap/chromium/", "/snap/brave/")

CHROMIUM = ["/etc/opt/chrome/policies/managed", "/etc/chromium/policies/managed",
            "/etc/chromium-browser/policies/managed", "/etc/brave/policies/managed",
            "/etc/opt/edge/policies/managed"]
FIREFOX = "/etc/firefox/policies/policies.json"
HOSTS = "/etc/hosts"
EXT = "/opt/focuslock/ext"                       # আমাদের বানানো extension
BEGIN, END = "# focuslock begin", "# focuslock end"
SAFE = {"216.239.38.120": ["google.com", "www.google.com", "google.com.bd", "www.google.com.bd"],
        "204.79.197.220": ["bing.com", "www.bing.com"]}
NFT = """table inet focuslock
delete table inet focuslock
table inet focuslock {
  chain dnsnat { type nat hook output priority -100;
    ip daddr != 127.0.0.0/8 udp dport 53 dnat ip to 1.1.1.3
    ip daddr != 127.0.0.0/8 tcp dport 53 dnat ip to 1.1.1.3
  }
  chain dnsblock { type filter hook output priority 0;
    ip6 daddr != ::1 udp dport 53 reject
    ip6 daddr != ::1 tcp dport 53 reject
    tcp dport 853 reject
    udp dport 853 reject
  }
  chain vpnblock { type filter hook output priority 0;
    oifname "lo" accept
    oifname "tun*" reject
    oifname "wg*" reject
    oifname "proton*" reject
    oifname "nord*" reject
    oifname "CloudflareWARP" reject
    udp dport { 500, 1194, 1701, 2408, 4500, 51820 } reject
    tcp dport { 1194, 1723 } reject
    meta l4proto { gre, esp } reject
  }
}
"""

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, 0o644)

def read(path, default):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return default

def extensions():
    """Web Store বন্ধ; নিজের ফোল্ডার থেকে Load unpacked চলে; VPN/proxy অনুমতি কেউ পায় না।"""
    settings = {"*": {"blocked_permissions": ["proxy", "vpnProvider"]}}
    for url in STORE_UPDATE:
        settings["update_url:" + url] = {"installation_mode": "blocked"}
    ours = read(EXT + "/id", "").strip()
    if ours:
        settings[ours] = {"installation_mode": "force_installed", "update_url": f"file://{EXT}/updates.xml"}
    return ours, settings

def chromium_policy(locked):
    ours, settings = extensions()
    p = {"URLBlocklist": PORN + PROXY + STORE + QUERIES + (LOCKED if locked else []),
         "SafeSitesFilterBehavior": 1, "ForceGoogleSafeSearch": True, "ForceYouTubeRestrict": 0,
         "IncognitoModeAvailability": 1, "BrowserGuestModeEnabled": False, "BrowserAddPersonEnabled": False,
         "DnsOverHttpsMode": "off", "ProxyMode": "direct", "ExtensionSettings": settings}
    if ours:
        p["3rdparty"] = {"extensions": {ours: {"locked": locked, "sites": LOCKED, "allow": CHAT}}}
    if locked:
        # শেষের "/" জরুরি: "youtube.com/s" লিখলে /shorts ও খুলে যায়
        p["URLAllowlist"] = CHAT + ["youtube.com/youtubei/", "youtube.com/s/", "youtube.com/iframe_api", "youtube.com/embed/",
                             "youtube-nocookie.com/embed/"]
    return p

def firefox_policy(locked):
    def pattern(site):
        host, _, path = site.partition("/")
        return f"*://*.{host}/{path}*"
    words = ["porn", "xxx", "xnxx", "xvideos", "xhamster", "hentai", "sexy", "sex+video", "sex%20video"]
    adult = [f"*://*/*{w}*" for word in words for w in sorted({word, word.capitalize(), word.upper()})]
    web = {"Block": [pattern(s) for s in PORN + PROXY + (LOCKED if locked else [])] + adult}
    if locked:
        web["Exceptions"] = [pattern(s) for s in CHAT]
    return {"policies": {"WebsiteFilter": web, "DisablePrivateBrowsing": True, "BlockAboutConfig": True,
                         "DNSOverHTTPS": {"Enabled": False, "Locked": True},
                         "Proxy": {"Mode": "none", "Locked": True},
                         "ExtensionSettings": {"*": {"installation_mode": "blocked"}}}}

def hosts_text(old, on=True):
    keep, inside = [], False
    for line in old.splitlines():
        if line == BEGIN:
            inside = True
        elif line == END:
            inside = False
        elif not inside:
            keep.append(line)
    if on:
        keep += [BEGIN] + [f"{ip} {h}" for ip, names in SAFE.items() for h in names] \
            + [f"0.0.0.0 {h}" for s in PORN + PROXY for h in (s, "www." + s)] + [END]
    return "\n".join(keep) + "\n"

def stop_unfiltered():
    """--disable-extensions দিয়ে খোলা ব্রাউজারে ফিল্টার থাকে না, তাই সেটা বন্ধ করা হয়।"""
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            exe = os.readlink(f"/proc/{pid}/exe")
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                args = f.read().split(b"\0")
            if exe.startswith(BROWSER_DIRS) and any(a == b"--disable-extensions" or a.startswith(b"--disable-extensions-except") for a in args):
                os.kill(int(pid), signal.SIGTERM)
        except OSError:
            pass

EDITORS = ("/usr/share/code", "/snap/code", "/usr/share/codium", "/snap/codium", "/app/extra/vscode")

def stop_editors():
    """লক চলাকালে VS Code বন্ধ (SIGTERM, তাই VS Code নিজে গুছিয়ে বন্ধ হয়)।"""
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if os.readlink(f"/proc/{pid}/exe").startswith(EDITORS):
                os.kill(int(pid), signal.SIGTERM)
        except OSError:
            pass

def apply(locked):
    if locked:
        stop_editors()
    text = json.dumps(chromium_policy(locked))
    for d in CHROMIUM:
        if read(d + "/focuslock.json", "") != text:  # বারবার লিখলে Chrome বারবার reload করে
            write(d + "/focuslock.json", text)
    write(FIREFOX, json.dumps(firefox_policy(locked)))
    with open(HOSTS) as f:  # পড়তে না পারলে থামবে, ফাঁকা ধরে hosts মুছবে না
        old = f.read()
    if hosts_text(old) != old:
        write(HOSTS, hosts_text(old))
    if shutil.which("nft"):
        subprocess.run(["nft", "-f", "-"], input=NFT, text=True)
    if shutil.which("pkill"):
        subprocess.run(["pkill", "-x", BYPASS])
    stop_unfiltered()

def remove():
    for path in [d + "/focuslock.json" for d in CHROMIUM] + [FIREFOX]:
        if os.path.exists(path):
            os.remove(path)
    if os.path.exists(FIREFOX + ".before-focuslock"):
        os.replace(FIREFOX + ".before-focuslock", FIREFOX)
    with open(HOSTS) as f:
        old = f.read()
    write(HOSTS, hosts_text(old, False))
    if shutil.which("nft"):
        subprocess.run(["nft", "delete", "table", "inet", "focuslock"])
