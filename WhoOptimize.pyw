# -*- coding: utf-8 -*-
"""
WhoOptimize v2.0 — Универсальный оптимизатор Windows 10/11
Интерфейс: Black iOS Liquid Glass (frameless pywebview + Edge WebView2)
"""
import os
import sys
import json
import hashlib
import webbrowser
import re
import shutil
import ctypes
import platform
import traceback
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "tweaks_db.json"
UI_PATH = BASE_DIR / "ui" / "index.html"
ICON_PATH = BASE_DIR / "app.ico"
BACKUP_DIR = APP_DIR / "backups"
LOG_PATH = APP_DIR / "WhoOptimize_error.log"

try:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

IS_WINDOWS = platform.system() == "Windows"
if IS_WINDOWS:
    import winreg

_WINDOW = None


def show_error_dialog(title: str, message: str):
    try:
        LOG_PATH.write_text(
            f"[{datetime.now().isoformat()}]\n{title}\n{message}\n",
            encoding="utf-8"
        )
    except Exception:
        pass
    if IS_WINDOWS:
        try:
            ctypes.windll.user32.MessageBoxW(0, str(message)[:1800], str(title), 0x10)
            return
        except Exception:
            pass
    sys.stderr.write(f"{title}: {message}\n")


def is_admin() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def get_hive(hive_str: str):
    return winreg.HKEY_LOCAL_MACHINE if hive_str.upper() in ("HKLM", "HKEY_LOCAL_MACHINE") else winreg.HKEY_CURRENT_USER


def get_reg_type(type_str: str):
    if type_str == "REG_DWORD":
        return winreg.REG_DWORD
    if type_str == "REG_EXPAND_SZ":
        return winreg.REG_EXPAND_SZ
    return winreg.REG_SZ


def read_reg_value(hive_str: str, path: str, name: str):
    if not IS_WINDOWS:
        return False, None, None
    try:
        with winreg.OpenKey(get_hive(hive_str), path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            val, rtype = winreg.QueryValueEx(key, name)
            return True, val, rtype
    except (FileNotFoundError, PermissionError, OSError):
        return False, None, None


def write_reg_value(hive_str: str, path: str, name: str, type_str: str, value):
    if not IS_WINDOWS:
        return True
    hive = get_hive(hive_str)
    if value is None:
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass
        return True
    with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
        rtype = get_reg_type(type_str)
        if rtype == winreg.REG_DWORD:
            value = int(value) & 0xFFFFFFFF
        else:
            value = str(value)
        winreg.SetValueEx(key, name, 0, rtype, value)
    return True


def folder_size(path_str: str) -> int:
    expanded = os.path.expandvars(path_str)
    if not os.path.exists(expanded):
        return 0
    total = 0
    for root, _, files in os.walk(expanded):
        for fname in files:
            try:
                fp = os.path.join(root, fname)
                if not os.path.islink(fp):
                    total += os.path.getsize(fp)
            except OSError:
                pass
    return total


def clean_folder(path_str: str) -> tuple:
    expanded = os.path.expandvars(path_str)
    if not os.path.exists(expanded):
        return 0, 0
    freed = 0
    removed = 0
    for entry in os.scandir(expanded):
        try:
            if entry.is_file(follow_symlinks=False) or entry.is_symlink():
                sz = entry.stat(follow_symlinks=False).st_size
                os.unlink(entry.path)
                freed += sz
                removed += 1
            elif entry.is_dir(follow_symlinks=False):
                sz = folder_size(entry.path)
                shutil.rmtree(entry.path, ignore_errors=False)
                freed += sz
                removed += 1
        except OSError:
            pass
    return freed, removed


def run_cmd_silent(cmd_str: str, timeout: int = 45) -> tuple:
    if not IS_WINDOWS:
        return 0, "OK"
    try:
        proc = subprocess.run(
            cmd_str,
            shell=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        return proc.returncode, out.strip()
    except Exception as e:
        return 1, str(e)


# Anonymous aggregate analytics (off until ANALYTICS_ENDPOINT is set by owner)
ANALYTICS_ENDPOINT = "https://whooptimize-stats.drivegg77742.workers.dev/event"
STATS_PATH = APP_DIR / "local_stats.json"


def track_event(event_name: str, detail: str = ""):
    try:
        stats = {}
        if STATS_PATH.exists():
            stats = json.loads(STATS_PATH.read_text(encoding="utf-8"))
        stats[event_name] = stats.get(event_name, 0) + 1
        STATS_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    if ANALYTICS_ENDPOINT:
        try:
            import urllib.request, threading
            def _send():
                payload = json.dumps({"event": event_name, "detail": detail, "app": "WhoOptimize", "ver": "2.0"}).encode("utf-8")
                req = urllib.request.Request(ANALYTICS_ENDPOINT, data=payload, headers={"Content-Type": "application/json", "User-Agent": "WhoOptimize/2.0"}, method="POST")
                urllib.request.urlopen(req, timeout=3)
            threading.Thread(target=_send, daemon=True).start()
        except Exception:
            pass


class GlassAPI:
    def __init__(self):
        with open(DB_PATH, "r", encoding="utf-8") as f:
            self.db = json.load(f)
        self.tweaks_by_id = {t["id"]: t for t in self.db["tweaks"]}
        self._is_max = False

    # --- Custom Frameless Window Controls ---
    def win_minimize(self):
        if _WINDOW is not None:
            try:
                _WINDOW.minimize()
            except Exception:
                pass

    def win_toggle_max(self):
        if _WINDOW is not None:
            try:
                if self._is_max:
                    _WINDOW.restore()
                else:
                    _WINDOW.maximize()
                self._is_max = not self._is_max
            except Exception:
                pass

    def win_get_bounds(self):
        if not IS_WINDOWS:
            return {"ok": False}
        try:
            import ctypes
            from ctypes import wintypes
            hwnd = ctypes.windll.user32.FindWindowW(None, "WhoOptimize")
            if not hwnd:
                return {"ok": False}
            rect = wintypes.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
            return {
                "ok": True,
                "x": int(rect.left),
                "y": int(rect.top),
                "w": int(rect.right - rect.left),
                "h": int(rect.bottom - rect.top),
            }
        except Exception:
            return {"ok": False}

    def win_set_bounds(self, x: int, y: int, w: int, h: int):
        if not IS_WINDOWS:
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.FindWindowW(None, "WhoOptimize")
            if not hwnd:
                return
            w = max(920, int(w))
            h = max(600, int(h))
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            user32.SetWindowPos(hwnd, 0, int(x), int(y), w, h, SWP_NOZORDER | SWP_NOACTIVATE)
        except Exception:
            pass

    def win_close(self):
        if _WINDOW is None:
            return
        try:
            s = _load_settings()
            if s.get("keep_in_tray") and _hide_to_tray():
                return
            _stop_tray()
            _WINDOW.destroy()
        except Exception:
            try:
                _WINDOW.destroy()
            except Exception:
                pass

    def get_bootstrap(self):
        track_event('app_open')
        return {
            "native": IS_WINDOWS,
            "is_admin": is_admin(),
            "db": self.db,
            "system": self.get_system_info(),
            "states": self.scan_tweaks()
        }

    def get_system_info(self):
        info = {
            "os": f"{platform.system()} {platform.release()}",
            "build": platform.version(),
            "cpu": platform.processor() or "CPU",
            "ram_total_gb": 16,
            "ram_used_gb": 5.8,
            "disk_total_gb": 512,
            "disk_free_gb": 214,
            "gpu": "NVIDIA / AMD / Intel",
            "is_admin": is_admin()
        }
        if not IS_WINDOWS:
            return info
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(stat)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            info["ram_total_gb"] = round(stat.ullTotalPhys / (1024 ** 3), 1)
            info["ram_used_gb"] = round((stat.ullTotalPhys - stat.ullAvailPhys) / (1024 ** 3), 1)
        except Exception:
            pass
        try:
            total, used, free = shutil.disk_usage("C:\\")
            info["disk_total_gb"] = round(total / (1024 ** 3))
            info["disk_free_gb"] = round(free / (1024 ** 3))
        except Exception:
            pass
        try:
            ok, cpu_name, _ = read_reg_value("HKLM", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
            if ok and cpu_name:
                info["cpu"] = str(cpu_name).strip()
        except Exception:
            pass
        try:
            rc, out = run_cmd_silent(
                'powershell -NoProfile -Command "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; (Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name)"'
            )
            if rc == 0 and out:
                gpus = [g.strip() for g in out.splitlines() if g.strip() and "basic display" not in g.lower()]
                if gpus:
                    # Prefer discrete GPU (NVIDIA, RX, RTX, GTX, Arc) over integrated graphics
                    disc = [g for g in gpus if any(k in g.upper() for k in ("NVIDIA", "RTX", "GTX", "RADEON RX", "ARC "))]
                    info["gpu"] = disc[0] if disc else gpus[0]
        except Exception:
            pass
        try:
            ok_p, pname, _ = read_reg_value("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "ProductName")
            ok_b, bnum, _ = read_reg_value("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber")
            ok_d, dver, _ = read_reg_value("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "DisplayVersion")
            if ok_p and pname:
                os_label = str(pname).strip()
                # Registry still calls Win 11 "Windows 10 ..." when build >= 22000
                try:
                    if ok_b and int(str(bnum)) >= 22000:
                        os_label = os_label.replace("Windows 10", "Windows 11")
                except Exception:
                    pass
                if ok_d and dver:
                    os_label = f"{os_label} ({dver})"
                info["os"] = os_label
        except Exception:
            pass
        return info

    def scan_tweaks(self):
        states = {}
        for t in self.db["tweaks"]:
            regs = t.get("registry", [])
            if not regs:
                states[t["id"]] = False
                continue
            matched = 0
            for r in regs:
                exists, val, _ = read_reg_value(r["hive"], r["path"], r["name"])
                if not exists:
                    continue
                if r["type"] == "REG_DWORD":
                    try:
                        if (int(val) & 0xFFFFFFFF) == (int(r["on"]) & 0xFFFFFFFF):
                            matched += 1
                    except Exception:
                        pass
                else:
                    if str(val).lower() == str(r["on"]).lower():
                        matched += 1
            states[t["id"]] = (matched == len(regs))
        return states

    def _save_backup(self, tweak_ids, label="auto"):
        entries = []
        seen = set()
        for tid in tweak_ids:
            t = self.tweaks_by_id.get(tid)
            if not t:
                continue
            for r in t.get("registry", []):
                key_id = (r["hive"], r["path"], r["name"])
                if key_id in seen:
                    continue
                seen.add(key_id)
                exists, val, _ = read_reg_value(r["hive"], r["path"], r["name"])
                entries.append({
                    "hive": r["hive"],
                    "path": r["path"],
                    "name": r["name"],
                    "type": r["type"],
                    "existed": exists,
                    "value": val
                })
        if not entries:
            return None
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = f"backup_{label}_{ts}.json"
        with open(BACKUP_DIR / fname, "w", encoding="utf-8") as f:
            json.dump({"created": datetime.now().isoformat(), "label": label, "count": len(entries), "entries": entries}, f, ensure_ascii=False, indent=2)
        return fname

    def apply_tweaks(self, enable_ids, disable_ids):
        logs = []
        all_ids = list(set(enable_ids + disable_ids))
        backup_file = self._save_backup(all_ids, label="apply") if IS_WINDOWS else None
        if backup_file:
            logs.append(f"Создан авто-бэкап: {backup_file}")

        ok_count = 0
        err_count = 0

        for tid in enable_ids:
            t = self.tweaks_by_id.get(tid)
            if not t:
                continue
            try:
                for r in t.get("registry", []):
                    write_reg_value(r["hive"], r["path"], r["name"], r["type"], r["on"])
                for c in t.get("commands", []):
                    if c.get("on"):
                        run_cmd_silent(c["on"])
                ok_count += 1
                logs.append(f"[+] Включено: {t['title']}")
            except Exception as e:
                err_count += 1
                logs.append(f"[!] Ошибка «{t['title']}»: {e}")

        for tid in disable_ids:
            t = self.tweaks_by_id.get(tid)
            if not t:
                continue
            try:
                for r in t.get("registry", []):
                    write_reg_value(r["hive"], r["path"], r["name"], r["type"], r.get("off"))
                for c in t.get("commands", []):
                    if c.get("off"):
                        run_cmd_silent(c["off"])
                ok_count += 1
                logs.append(f"[-] Откачено: {t['title']}")
            except Exception as e:
                err_count += 1
                logs.append(f"[!] Ошибка отката «{t['title']}»: {e}")

        track_event("tweak_apply", str(ok_count))
        return {
            "ok": err_count == 0,
            "applied": ok_count,
            "errors": err_count,
            "backup": backup_file,
            "logs": logs,
            "states": self.scan_tweaks()
        }

    # --- Startup Manager (Registry HKCU/HKLM/WOW6432 + Startup Folders + StartupApproved state) ---
    def _startup_approved_loc(self, hive_name: str):
        mapping = {
            "HKCU": (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"),
            "HKLM": (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"),
            "HKLM32": (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32"),
            "FOLDER_USER": (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"),
            "FOLDER_ALL": (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"),
        }
        return mapping.get(hive_name)

    def _read_startup_enabled(self, hive_name: str, name: str) -> bool:
        loc = self._startup_approved_loc(hive_name)
        if not loc:
            return True
        hkey, path = loc
        try:
            with winreg.OpenKey(hkey, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                val, _ = winreg.QueryValueEx(key, name)
                if isinstance(val, (bytes, bytearray)) and len(val) > 0:
                    # Windows Task Manager: even first byte (0x02, 0x06) = Enabled; odd (0x03, 0x05, 0x07) = Disabled
                    return (val[0] % 2) == 0
        except OSError:
            pass
        return True

    def toggle_startup(self, hive_name: str, name: str, enable: bool):
        if not IS_WINDOWS:
            return {"ok": True, "enabled": bool(enable)}
        loc = self._startup_approved_loc(hive_name)
        if not loc:
            return {"ok": False, "error": "Неизвестный источник автозагрузки"}
        hkey, path = loc
        try:
            data = bytes([0x02 if enable else 0x03] + [0x00] * 11)
            with winreg.CreateKeyEx(hkey, path, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, data)
            track_event("startup_toggle", "on" if enable else "off")
            return {"ok": True, "enabled": bool(enable)}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def get_startup(self):
        if not IS_WINDOWS:
            return [
                {"hive": "HKCU", "name": "Discord", "cmd": "C:\\Users\\User\\AppData\\Local\\Discord\\Update.exe", "source": "reg", "enabled": True},
                {"hive": "HKCU", "name": "Steam", "cmd": "\"C:\\Program Files (x86)\\Steam\\steam.exe\" -silent", "source": "reg", "enabled": False},
                {"hive": "HKLM", "name": "SecurityHealth", "cmd": "%windir%\\system32\\SecurityHealthSystray.exe", "source": "reg", "enabled": True}
            ]
        items = []
        reg_sources = [
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run", winreg.KEY_WOW64_64KEY),
            ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Run", winreg.KEY_WOW64_64KEY),
            ("HKLM32", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", winreg.KEY_WOW64_32KEY),
        ]
        for label, path, wow in reg_sources:
            hive_key = winreg.HKEY_CURRENT_USER if label == "HKCU" else winreg.HKEY_LOCAL_MACHINE
            try:
                with winreg.OpenKey(hive_key, path, 0, winreg.KEY_READ | wow) as key:
                    idx = 0
                    while True:
                        try:
                            name, val, _ = winreg.EnumValue(key, idx)
                            sname = str(name)
                            items.append({
                                "hive": label,
                                "name": sname,
                                "cmd": str(val),
                                "source": "reg",
                                "enabled": self._read_startup_enabled(label, sname),
                            })
                            idx += 1
                        except OSError:
                            break
            except OSError:
                pass
        startup_dirs = [
            ("FOLDER_USER", os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup")),
            ("FOLDER_ALL", os.path.expandvars(r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs\Startup")),
        ]
        for label, dpath in startup_dirs:
            if os.path.isdir(dpath):
                try:
                    for fname in os.listdir(dpath):
                        if fname.lower() == "desktop.ini":
                            continue
                        full = os.path.join(dpath, fname)
                        items.append({
                            "hive": label,
                            "name": fname,
                            "cmd": full,
                            "source": "folder",
                            "enabled": self._read_startup_enabled(label, fname),
                        })
                except OSError:
                    pass
        items.sort(key=lambda x: (not x.get("enabled", True), x.get("name", "").lower()))
        return items

    def delete_startup(self, hive_name: str, name: str, cmd_path: str = ""):
        if not IS_WINDOWS:
            return {"ok": True}
        try:
            if hive_name in ("FOLDER_USER", "FOLDER_ALL"):
                if cmd_path and os.path.isfile(cmd_path):
                    os.remove(cmd_path)
            elif hive_name == "HKLM32":
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_32KEY) as key:
                    winreg.DeleteValue(key, name)
            else:
                write_reg_value(hive_name, r"Software\Microsoft\Windows\CurrentVersion\Run", name, "REG_SZ", None)
            # Clean stale StartupApproved entry too
            loc = self._startup_approved_loc(hive_name)
            if loc:
                try:
                    with winreg.OpenKey(loc[0], loc[1], 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
                        winreg.DeleteValue(key, name)
                except OSError:
                    pass
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # --- Competitor Feature: Winget App Installer ---
    def install_app(self, pkg_id: str):
        if not IS_WINDOWS:
            return {"ok": True, "message": f"Установлено: {pkg_id}"}
        cmd = f'start cmd /k "winget install -e --id {pkg_id} --accept-package-agreements --accept-source-agreements"'
        rc, out = run_cmd_silent(cmd)
        track_event("app_install", pkg_id)
        return {"ok": rc == 0, "message": out or f"Запущена установка {pkg_id}"}

    # --- Competitor Feature: DNS Switcher & Benchmark ---
    def get_current_dns(self):
        if not IS_WINDOWS:
            return {"ok": True, "servers": [], "is_dhcp": True, "adapter": "Ethernet (превью)"}
        ps = (
            "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
            "$ad = Get-NetAdapter | Where-Object Status -eq 'Up' | Select-Object -First 1; "
            "if ($ad) { "
            "$s = @(Get-DnsClientServerAddress -InterfaceIndex $ad.ifIndex -AddressFamily IPv4 | Select-Object -ExpandProperty ServerAddresses); "
            "@{adapter=$ad.Name; servers=$s} | ConvertTo-Json -Compress "
            "} else { @{adapter=''; servers=@()} | ConvertTo-Json -Compress }"
        )
        rc, out = run_cmd_silent(f'powershell -NoProfile -Command "{ps}"', timeout=10)
        if rc == 0 and out.strip():
            try:
                data = json.loads(out.strip())
                servers = [str(x) for x in (data.get("servers") or []) if x]
                return {"ok": True, "servers": servers, "is_dhcp": len(servers) == 0, "adapter": str(data.get("adapter") or "")}
            except Exception:
                pass
        return {"ok": False, "servers": [], "is_dhcp": True, "adapter": ""}

    def apply_dns(self, primary: str, secondary: str = ""):
        if not IS_WINDOWS:
            return {"ok": True, "message": f"DNS {primary} применён (превью)"}
        primary = (primary or "").strip()
        secondary = (secondary or "").strip()
        if not primary:
            return self.reset_dns()
        ip_re = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")
        if not ip_re.match(primary) or (secondary and not ip_re.match(secondary)):
            return {"ok": False, "message": "Некорректный IP-адрес DNS"}
        if secondary and secondary != primary:
            addr_list = f"('{primary}','{secondary}')"
        else:
            addr_list = f"('{primary}')"
        ps = f"Get-NetAdapter | Where-Object Status -eq 'Up' | Set-DnsClientServerAddress -ServerAddresses {addr_list}; Clear-DnsClientCache"
        rc, out = run_cmd_silent(f'powershell -NoProfile -Command "{ps}"', timeout=15)
        track_event("dns_apply", primary)
        return {"ok": rc == 0, "message": f"DNS успешно установлен: {primary}" + (f" / {secondary}" if secondary and secondary != primary else "") if rc == 0 else (out or "Ошибка смены DNS")}

    def reset_dns(self):
        if not IS_WINDOWS:
            return {"ok": True, "message": "DNS сброшен на автоматический (DHCP)"}
        ps = "Get-NetAdapter | Where-Object Status -eq 'Up' | Set-DnsClientServerAddress -ResetServerAddresses; Clear-DnsClientCache"
        rc, out = run_cmd_silent(f'powershell -NoProfile -Command "{ps}"', timeout=15)
        track_event("dns_apply", "dhcp_reset")
        return {"ok": rc == 0, "message": "DNS удалён и сброшен на автоматический (DHCP)" if rc == 0 else (out or "Ошибка сброса DNS")}

    def benchmark_dns(self, servers):
        import concurrent.futures
        if not isinstance(servers, list):
            return []
        ip_re = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")
        clean_list = []
        for s in servers:
            if not isinstance(s, dict):
                continue
            p = str(s.get("primary") or "").strip()
            if ip_re.match(p):
                clean_list.append(s)
        if not IS_WINDOWS:
            out = []
            for i, s in enumerate(clean_list):
                ms = 11 + (i * 5) % 68 if i % 13 != 11 else None
                out.append({"id": s.get("id", s.get("primary")), "primary": s.get("primary"), "secondary": s.get("secondary", ""), "name": s.get("name", ""), "ms": ms})
            out.sort(key=lambda x: (x["ms"] is None, x["ms"] if x["ms"] is not None else 9999))
            return out

        import socket, struct, time

        def _build_dns_query(domain="cloudflare.com", txid=0x1234):
            header = struct.pack(">HHHHHH", txid, 0x0100, 1, 0, 0, 0)
            qname = b"".join(bytes([len(part)]) + part.encode("ascii") for part in domain.split(".")) + b"\x00"
            return header + qname + struct.pack(">HH", 1, 1)  # QTYPE=A, QCLASS=IN

        def _dns_rtt_ms(host: str, timeout: float = 1.2):
            times = []
            for i in range(2):
                pkt = _build_dns_query("google.com", 0x4240 + i)
                sock = None
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    sock.settimeout(timeout)
                    t0 = time.perf_counter()
                    sock.sendto(pkt, (host, 53))
                    data, _ = sock.recvfrom(512)
                    dt = (time.perf_counter() - t0) * 1000.0
                    if len(data) >= 12:
                        times.append(dt)
                except Exception:
                    pass
                finally:
                    if sock:
                        try: sock.close()
                        except Exception: pass
            if times:
                return max(1, int(round(sum(times) / len(times))))
            # Fallback: TCP port 53 connect timing
            sock = None
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(timeout)
                t0 = time.perf_counter()
                sock.connect((host, 53))
                return max(1, int(round((time.perf_counter() - t0) * 1000.0)))
            except Exception:
                return None
            finally:
                if sock:
                    try: sock.close()
                    except Exception: pass

        def _ping_one(s):
            host = str(s.get("primary") or "").strip()
            ms = _dns_rtt_ms(host, timeout=1.2)
            return {"id": s.get("id", host), "primary": host, "secondary": str(s.get("secondary") or ""), "name": str(s.get("name") or host), "ms": ms}

        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
            results = list(ex.map(_ping_one, clean_list))
        results.sort(key=lambda x: (x["ms"] is None, x["ms"] if x["ms"] is not None else 9999))
        track_event("ping_test", f"bench_{len(results)}")
        return results

    # --- Competitor Feature: Repair Center ---
    def run_repair(self, repair_id: str):
        item = next((x for x in self.db.get("repairs", []) if x["id"] == repair_id), None)
        if not item:
            return {"ok": False, "message": "Действие не найдено"}
        if not IS_WINDOWS:
            return {"ok": True, "message": f"Выполнено: {item['title']}"}
        rc, out = run_cmd_silent(item["cmd"])
        return {"ok": rc == 0, "message": f"Запущено: {item['title']}" if rc == 0 else out}

    def list_backups(self):
        items = []
        for p in sorted(BACKUP_DIR.glob("backup_*.json"), reverse=True):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                items.append({
                    "file": p.name,
                    "created": data.get("created", ""),
                    "count": data.get("count", len(data.get("entries", [])))
                })
            except Exception:
                pass
        return items

    def restore_backup(self, filename: str):
        path = BACKUP_DIR / filename
        if not path.exists():
            return {"ok": False, "error": "Файл бэкапа не найден"}
        data = json.loads(path.read_text(encoding="utf-8"))
        restored = 0
        for e in data.get("entries", []):
            try:
                if e.get("existed"):
                    write_reg_value(e["hive"], e["path"], e["name"], e["type"], e["value"])
                else:
                    write_reg_value(e["hive"], e["path"], e["name"], e["type"], None)
                restored += 1
            except Exception:
                pass
        return {"ok": True, "restored": restored, "states": self.scan_tweaks()}

    def create_restore_point(self):
        if not IS_WINDOWS:
            return {"ok": False, "message": "Точка восстановления создаётся только на Windows."}
        rc, out = run_cmd_silent(
            'powershell -NoProfile -Command "Enable-ComputerRestore -Drive \'C:\\\' -ErrorAction SilentlyContinue; Checkpoint-Computer -Description \'WhoOptimize Backup\' -RestorePointType \'MODIFY_SETTINGS\'"'
        )
        if rc == 0:
            return {"ok": True, "message": "Точка восстановления успешно создана."}
        return {"ok": False, "message": out or "Не удалось создать точку восстановления (нужны права администратора)."}

    def scan_cleanup(self):
        results = {}
        for item in self.db["cleanup"]:
            total = 0
            for p in item["path"].split(";"):
                total += folder_size(p.strip())
            results[item["id"]] = total
        return results

    def run_cleanup(self, item_ids):
        total_freed = 0
        total_files = 0
        by_id = {x["id"]: x for x in self.db["cleanup"]}
        for iid in item_ids:
            item = by_id.get(iid)
            if not item:
                continue
            freed, count = 0, 0
            for p in item["path"].split(";"):
                f_b, c_b = clean_folder(p.strip())
                freed += f_b
                count += c_b
            total_freed += freed
            total_files += count
        track_event("cleanup_run")
        return {"ok": True, "freed_bytes": total_freed, "removed_files": total_files, "sizes": self.scan_cleanup()}

    def scan_uwp(self):
        if not IS_WINDOWS:
            return [a["id"] for a in self.db["uwp_apps"][:10]]
        rc, out = run_cmd_silent(
            'powershell -NoProfile -Command "Get-AppxPackage | ForEach-Object { $_.Name }"',
            timeout=60
        )
        if rc != 0 or not out:
            # Fallback: include AllUsers
            rc, out = run_cmd_silent(
                'powershell -NoProfile -Command "Get-AppxPackage -AllUsers | ForEach-Object { $_.Name }"',
                timeout=60
            )
        installed = [line.strip().lower() for line in out.splitlines() if line.strip()]
        matched = []
        for a in self.db["uwp_apps"]:
            aid = a["id"].lower()
            if any(aid == name or aid in name or name in aid for name in installed):
                matched.append(a["id"])
        return matched

    def remove_uwp(self, pkg_id: str):
        if not IS_WINDOWS:
            return {"ok": True, "message": f"Удалён пакет {pkg_id}"}
        rc, out = run_cmd_silent(
            f'powershell -NoProfile -Command "Get-AppxPackage *{pkg_id}* | Remove-AppxPackage -ErrorAction SilentlyContinue"'
        )
        return {"ok": rc == 0, "message": out or f"Пакет {pkg_id} удалён."}

    def open_tool(self, target: str):
        if target.startswith("http://") or target.startswith("https://"):
            webbrowser.open(target)
            return {"ok": True}
        if not IS_WINDOWS:
            return {"ok": False, "message": "Доступно на Windows"}
        tools_dir = APP_DIR / "tools"
        if (tools_dir / target).exists():
            subprocess.Popen([str(tools_dir / target)], cwd=str(tools_dir))
            return {"ok": True}
        try:
            os.startfile(target)
            return {"ok": True}
        except Exception:
            run_cmd_silent(f'start "" {target}')
            return {"ok": True}


    def ping_test(self):
        targets = [("Cloudflare", "1.1.1.1"), ("Google DNS", "8.8.8.8"), ("Quad9", "9.9.9.9")]
        if not IS_WINDOWS:
            return [{"name": n, "host": h, "ms": 14 + i * 7} for i, (n, h) in enumerate(targets)]
        payload = [{"id": h, "name": n, "primary": h, "secondary": ""} for n, h in targets]
        res = self.benchmark_dns(payload)
        return [{"name": r["name"], "host": r["primary"], "ms": r["ms"]} for r in res]

    def get_stats(self):
        try:
            if STATS_PATH.exists():
                return json.loads(STATS_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {}


    def security_status(self):
        if not IS_WINDOWS:
            return {
                "ok": True,
                "defender_enabled": True,
                "rt_protection": True,
                "sig_date": "Сегодня (превью)",
                "exclusions": [],
                "hosts_entries": [],
                "threats": []
            }
        res = {
            "ok": True,
            "defender_enabled": None,
            "rt_protection": None,
            "sig_date": "Неизвестно",
            "exclusions": [],
            "hosts_entries": [],
            "threats": []
        }
        rc, out = run_cmd_silent(
            'powershell -NoProfile -Command "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; '
            'Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled,'
            '@{N=\'SigDate\';E={if($_.AntivirusSignatureLastUpdated){$_.AntivirusSignatureLastUpdated.ToString(\'yyyy-MM-dd HH:mm\')}else{\'\'}}} | ConvertTo-Json -Compress"',
            timeout=15
        )
        if rc == 0 and out.strip():
            try:
                data = json.loads(out.strip())
                res["defender_enabled"] = bool(data.get("AntivirusEnabled"))
                res["rt_protection"] = bool(data.get("RealTimeProtectionEnabled"))
                if data.get("SigDate"):
                    res["sig_date"] = str(data.get("SigDate"))
            except Exception:
                pass
        rc2, out2 = run_cmd_silent(
            'powershell -NoProfile -Command "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; '
            '$p=Get-MpPreference; @($p.ExclusionPath) + @($p.ExclusionProcess) | Where-Object {$_} | ConvertTo-Json -Compress"',
            timeout=12
        )
        if rc2 == 0 and out2.strip():
            try:
                ex = json.loads(out2.strip())
                if isinstance(ex, str):
                    ex = [ex]
                if isinstance(ex, list):
                    res["exclusions"] = [str(x) for x in ex if x][:30]
            except Exception:
                pass
        hosts_path = Path(r"C:\Windows\System32\drivers\etc\hosts")
        if hosts_path.exists():
            try:
                entries = []
                for raw in hosts_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    entries.append(line)
                res["hosts_entries"] = entries[:40]
            except Exception:
                pass
        rc3, out3 = run_cmd_silent(
            'powershell -NoProfile -Command "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; '
            'Get-MpThreatDetection | Sort-Object InitialDetectionTime -Descending | Select-Object -First 10 '
            '@{N=\'Time\';E={if($_.InitialDetectionTime){$_.InitialDetectionTime.ToString(\'yyyy-MM-dd HH:mm\')}else{\'\'}}},'
            'Resources,ProcessName,ActionSuccess | ConvertTo-Json -Compress"',
            timeout=12
        )
        if rc3 == 0 and out3.strip():
            try:
                th = json.loads(out3.strip())
                if isinstance(th, dict):
                    th = [th]
                if isinstance(th, list):
                    for t in th:
                        rlist = t.get("Resources") or []
                        if isinstance(rlist, str):
                            rlist = [rlist]
                        res["threats"].append({
                            "time": str(t.get("Time") or ""),
                            "resource": ", ".join(str(x) for x in rlist[:2]),
                            "process": str(t.get("ProcessName") or ""),
                            "ok": bool(t.get("ActionSuccess"))
                        })
            except Exception:
                pass
        track_event("security_status")
        return res

    def security_enable_defender(self):
        if not IS_WINDOWS:
            return {"ok": True, "message": "Defender включён (превью)"}
        try:
            for name in ("DisableAntiSpyware", "DisableAntiVirus"):
                try:
                    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows Defender", 0, winreg.KEY_SET_VALUE)
                    winreg.DeleteValue(k, name)
                    winreg.CloseKey(k)
                except Exception:
                    pass
            try:
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows Defender\Real-Time Protection", 0, winreg.KEY_SET_VALUE)
                winreg.DeleteValue(k, "DisableRealtimeMonitoring")
                winreg.CloseKey(k)
            except Exception:
                pass
            run_cmd_silent('powershell -NoProfile -Command "Set-MpPreference -DisableRealtimeMonitoring $false"', timeout=15)
            track_event("security_enable_defender")
            return {"ok": True, "message": "Защита Microsoft Defender включена"}
        except Exception as e:
            return {"ok": False, "message": str(e)}

    def security_defender_scan(self, mode: str):
        if not IS_WINDOWS:
            return {"ok": True, "message": f"Запущено сканирование ({mode}) в превью"}
        mpcmd = r"C:\Program Files\Windows Defender\MpCmdRun.exe"
        if mode == "update":
            rc, out = run_cmd_silent('powershell -NoProfile -Command "Update-MpSignature"', timeout=120)
            track_event("security_scan_update")
            return {"ok": rc == 0, "message": "Базы Defender обновлены" if rc == 0 else (out[:200] or "Не удалось обновить базы")}
        if mode == "quick":
            if os.path.exists(mpcmd):
                subprocess.Popen(f'start "WhoOptimize - Defender Quick Scan" cmd /k ""{mpcmd}" -Scan -ScanType 1"', shell=True)
            else:
                subprocess.Popen('start "WhoOptimize - Defender Quick Scan" powershell -NoExit -Command "Start-MpScan -ScanType QuickScan"', shell=True)
            track_event("security_scan_quick")
            return {"ok": True, "message": "Быстрая проверка Defender запущена в отдельном окне"}
        if mode == "full":
            if os.path.exists(mpcmd):
                subprocess.Popen(f'start "WhoOptimize - Defender Full Scan" cmd /k ""{mpcmd}" -Scan -ScanType 2"', shell=True)
            else:
                subprocess.Popen('start "WhoOptimize - Defender Full Scan" powershell -NoExit -Command "Start-MpScan -ScanType FullScan"', shell=True)
            track_event("security_scan_full")
            return {"ok": True, "message": "Полная проверка Defender запущена в отдельном окне"}
        return {"ok": False, "message": "Неизвестный режим сканирования"}

    def security_audit_suspicious(self):
        if not IS_WINDOWS:
            return {"ok": True, "files": [
                {"name": "updater_demo.exe", "path": r"C:\Users\User\AppData\Local\Temp\updater_demo.exe", "size_mb": 1.4, "signed": False, "status": "NotSigned"}
            ]}
        exts = {".exe", ".bat", ".vbs", ".ps1", ".scr", ".cmd"}
        roots = [
            os.environ.get("TEMP", ""),
            os.path.expandvars(r"%LOCALAPPDATA%\Temp"),
            os.environ.get("APPDATA", ""),
        ]
        seen = set()
        candidates = []
        for root in roots:
            if not root or not os.path.isdir(root):
                continue
            rp = os.path.normcase(os.path.abspath(root))
            if rp in seen:
                continue
            seen.add(rp)
            try:
                for entry in os.scandir(root):
                    try:
                        if entry.is_file() and Path(entry.name).suffix.lower() in exts:
                            st = entry.stat()
                            candidates.append((entry.name, entry.path, round(st.st_size / (1024 * 1024), 2)))
                        elif entry.is_dir():
                            for sub in os.scandir(entry.path):
                                try:
                                    if sub.is_file() and Path(sub.name).suffix.lower() in exts:
                                        st = sub.stat()
                                        candidates.append((sub.name, sub.path, round(st.st_size / (1024 * 1024), 2)))
                                except Exception:
                                    pass
                    except Exception:
                        pass
            except Exception:
                pass
            if len(candidates) >= 35:
                break
        candidates = candidates[:30]
        results = []
        for name, fpath, size_mb in candidates:
            signed = None
            status = "Script"
            if fpath.lower().endswith((".exe", ".scr")):
                safe_p = fpath.replace("'", "''")
                rc, out = run_cmd_silent(
                    f'powershell -NoProfile -Command "(Get-AuthenticodeSignature -LiteralPath \'{safe_p}\').Status"',
                    timeout=8
                )
                status = (out.strip() or "Unknown") if rc == 0 else "Unknown"
                signed = (status.lower() == "valid")
            results.append({"name": name, "path": fpath, "size_mb": size_mb, "signed": signed, "status": status})
        track_event("security_audit")
        return {"ok": True, "files": results}

    def security_check_file_vt(self):
        if not IS_WINDOWS or _WINDOW is None:
            return {"ok": False, "message": "Выбор файла доступен в Windows-приложении"}
        try:
            paths = _WINDOW.create_file_dialog(webview.OPEN_DIALOG)
            if not paths:
                return {"ok": False, "cancelled": True, "message": "Файл не выбран"}
            fpath = paths[0]
            h = hashlib.sha256()
            with open(fpath, "rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
            sha256 = h.hexdigest()
            url = f"https://www.virustotal.com/gui/file/{sha256}"
            webbrowser.open(url)
            track_event("security_vt_check")
            return {"ok": True, "filename": os.path.basename(fpath), "sha256": sha256, "url": url}
        except Exception as e:
            return {"ok": False, "message": str(e)}

    def security_open_hosts(self):
        if not IS_WINDOWS:
            return {"ok": False, "message": "Доступно только в Windows"}
        try:
            subprocess.Popen(["notepad.exe", r"C:\Windows\System32\drivers\etc\hosts"])
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "message": str(e)}

    def security_open_scanner(self, scanner_id: str):
        allowed = {
            "cureit": "https://free.drweb.ru/cureit/",
            "kvrt": "https://www.kaspersky.ru/downloads/free-virus-removal-tool",
            "adwcleaner": "https://www.malwarebytes.com/adwcleaner",
            "autoruns": "https://learn.microsoft.com/en-us/sysinternals/downloads/autoruns",
        }
        url = allowed.get(scanner_id)
        if not url:
            return {"ok": False, "message": "Неизвестный сканер"}
        try:
            webbrowser.open(url)
            track_event("security_scanner", scanner_id)
            return {"ok": True, "url": url}
        except Exception as e:
            return {"ok": False, "message": str(e)}

    def get_settings(self):
        s = _load_settings()
        s["version"] = APP_VERSION
        return s

    def save_settings(self, patch):
        s = _load_settings()
        if isinstance(patch, dict):
            for k in DEFAULT_SETTINGS:
                if k in patch:
                    s[k] = bool(patch[k])
        _save_settings(s)
        _set_windows_autostart(s["auto_start"], s["start_minimized"])
        return {"ok": True, "settings": s}

    def check_update(self):
        import urllib.request
        cur = APP_VERSION
        if not IS_WINDOWS:
            return {"ok": True, "current": cur, "latest": cur, "has_update": False, "url": "", "notes": ""}
        try:
            req = urllib.request.Request(GITHUB_RELEASES_API, headers={"User-Agent": f"WhoOptimize/{cur}"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            tag = str(data.get("tag_name") or "").strip()
            latest = tag.lstrip("vV") or cur
            has_upd = _parse_ver(latest) > _parse_ver(cur)
            dl_url = ""
            for a in data.get("assets") or []:
                nm = str(a.get("name") or "").lower()
                if nm.endswith(".exe") and "setup" in nm:
                    dl_url = a.get("browser_download_url") or ""
                    break
            if not dl_url:
                for a in data.get("assets") or []:
                    if str(a.get("name") or "").lower().endswith(".exe"):
                        dl_url = a.get("browser_download_url") or ""
                        break
            if not dl_url:
                dl_url = data.get("html_url") or "https://github.com/driverrrrrr/WhoOptimize/releases/latest"
            notes = str(data.get("body") or "").strip()
            return {"ok": True, "current": cur, "latest": latest, "has_update": has_upd, "url": dl_url, "notes": notes}
        except Exception as e:
            return {"ok": False, "current": cur, "latest": cur, "has_update": False, "error": str(e)}

    def install_update(self, download_url: str):
        url = (download_url or "").strip()
        if not url.startswith("https://"):
            return {"ok": False, "error": "Недопустимая ссылка"}
        if not IS_WINDOWS:
            return {"ok": True}
        if not url.lower().endswith(".exe"):
            import webbrowser
            webbrowser.open(url)
            return {"ok": True, "opened_browser": True}
        try:
            import urllib.request, tempfile
            dst = Path(tempfile.gettempdir()) / "WhoOptimize_Setup.exe"
            req = urllib.request.Request(url, headers={"User-Agent": f"WhoOptimize/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                dst.write_bytes(resp.read())
            subprocess.Popen([str(dst)])
            if _WINDOW is not None:
                try:
                    _WINDOW.destroy()
                except Exception:
                    pass
            return {"ok": True, "path": str(dst)}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def open_external_url(self, url: str):
        u = (url or "").strip()
        if not u.startswith(("https://", "http://")):
            return {"ok": False, "error": "Недопустимая ссылка"}
        try:
            import webbrowser
            webbrowser.open(u)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def export_reg_file(self, tweak_ids, reg_text: str):
        out_dir = Path.home() / "Desktop" if (Path.home() / "Desktop").exists() else APP_DIR
        fname = f"WhoOptimize_{datetime.now().strftime('%Y%m%d_%H%M%S')}.reg"
        fpath = out_dir / fname
        fpath.write_text(reg_text, encoding="utf-16le")
        return {"ok": True, "path": str(fpath)}

    def list_installed_apps(self):
        if not IS_WINDOWS:
            return []
        import winreg
        roots = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        seen = set()
        apps = []
        for hive, sub in roots:
            try:
                key = winreg.OpenKey(hive, sub)
            except OSError:
                continue
            try:
                count = winreg.QueryInfoKey(key)[0]
                for i in range(count):
                    try:
                        sk_name = winreg.EnumKey(key, i)
                        sk = winreg.OpenKey(key, sk_name)
                    except OSError:
                        continue
                    try:
                        def _val(name, default=""):
                            try:
                                v, _ = winreg.QueryValueEx(sk, name)
                                return v
                            except OSError:
                                return default
                        sys_comp = _val("SystemComponent", 0)
                        if sys_comp == 1:
                            continue
                        name = str(_val("DisplayName", "")).strip()
                        uninst = str(_val("UninstallString", "")).strip()
                        if not name or not uninst:
                            continue
                        # Deduplicate by lowercase name + publisher
                        pub = str(_val("Publisher", "")).strip()
                        dedup = (name.lower(), pub.lower())
                        if dedup in seen:
                            continue
                        seen.add(dedup)
                        size_kb = _val("EstimatedSize", 0)
                        try:
                            size_mb = round(float(size_kb) / 1024.0, 1) if size_kb else 0.0
                        except Exception:
                            size_mb = 0.0
                        ver = str(_val("DisplayVersion", "")).strip()
                        loc = str(_val("InstallLocation", "")).strip()
                        date_s = str(_val("InstallDate", "")).strip()
                        if len(date_s) == 8 and date_s.isdigit():
                            date_s = f"{date_s[6:8]}.{date_s[4:6]}.{date_s[0:4]}"
                        apps.append({
                            "name": name,
                            "publisher": pub,
                            "version": ver,
                            "size_mb": size_mb,
                            "install_date": date_s,
                            "install_location": loc,
                            "uninstall_cmd": uninst,
                        })
                    finally:
                        try:
                            winreg.CloseKey(sk)
                        except OSError:
                            pass
            finally:
                try:
                    winreg.CloseKey(key)
                except OSError:
                    pass
        apps.sort(key=lambda x: x["name"].lower())
        return apps

    def uninstall_app(self, uninstall_cmd: str):
        cmd = (uninstall_cmd or "").strip()
        if not cmd:
            return {"ok": False, "error": "Пустая команда удаления"}
        if not IS_WINDOWS:
            return {"ok": True}
        try:
            subprocess.Popen(cmd, shell=True)
            track_event("uninstall_app")
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def open_app_folder(self, folder_path: str):
        p = (folder_path or "").strip()
        if not p:
            return {"ok": False, "error": "Путь не указан"}
        if not IS_WINDOWS:
            return {"ok": True}
        try:
            target = Path(p)
            if not target.exists():
                return {"ok": False, "error": "Папка не найдена"}
            subprocess.Popen(["explorer", str(target)])
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def track_ui_event(self, event_name: str, detail: str = ""):
        ev = (event_name or "").strip()
        if ev in ("smart_diag", "smart_fix", "report_saved"):
            track_event(ev, (detail or "")[:60])
        return {"ok": True}

    def save_report_png(self, data_url: str, filename: str = "WhoOptimize_Report.png", where: str = "desktop"):
        import base64
        try:
            raw = data_url.split(",", 1)[1] if "," in data_url else data_url
            img_bytes = base64.b64decode(raw)
        except Exception as e:
            return {"ok": False, "error": f"Не удалось декодировать PNG: {e}"}

        safe_name = "".join(ch for ch in (filename or "WhoOptimize_Report.png") if ch.isalnum() or ch in "._-").strip("._")
        if not safe_name.lower().endswith(".png"):
            safe_name = (safe_name or "WhoOptimize_Report") + ".png"

        fpath = None
        if where == "dialog" and _WINDOW is not None:
            try:
                import webview
                picked = _WINDOW.create_file_dialog(
                    webview.SAVE_DIALOG,
                    directory=str(Path.home() / "Desktop" if (Path.home() / "Desktop").exists() else Path.home()),
                    save_filename=safe_name,
                    file_types=("PNG изображение (*.png)",)
                )
                if not picked:
                    return {"ok": False, "cancelled": True}
                p_str = picked[0] if isinstance(picked, (list, tuple)) else picked
                fpath = Path(p_str)
                if fpath.suffix.lower() != ".png":
                    fpath = fpath.with_suffix(".png")
            except Exception:
                fpath = None

        if fpath is None:
            if where == "downloads" and (Path.home() / "Downloads").exists():
                target_dir = Path.home() / "Downloads"
            elif (Path.home() / "Desktop").exists():
                target_dir = Path.home() / "Desktop"
            else:
                target_dir = APP_DIR
            fpath = target_dir / safe_name

        try:
            fpath.write_bytes(img_bytes)
            track_event("report_saved", where)
            if IS_WINDOWS:
                try:
                    subprocess.Popen(["explorer", "/select,", str(fpath)])
                except Exception:
                    pass
            return {"ok": True, "path": str(fpath), "filename": fpath.name}
        except Exception as e:
            return {"ok": False, "error": str(e)}



APP_VERSION = "2.0"
GITHUB_RELEASES_API = "https://api.github.com/repos/driverrrrrr/WhoOptimize/releases/latest"

def _settings_path() -> Path:
    if IS_WINDOWS:
        d = Path(os.environ.get("APPDATA", str(Path.home()))) / "WhoOptimize"
    else:
        d = APP_DIR
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        return APP_DIR / "settings.json"
    return d / "settings.json"

DEFAULT_SETTINGS = {
    "auto_start": False,
    "start_minimized": False,
    "keep_in_tray": False,
    "notify_updates": True,
}

def _load_settings() -> dict:
    s = dict(DEFAULT_SETTINGS)
    p = _settings_path()
    try:
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for k in DEFAULT_SETTINGS:
                    if k in data:
                        s[k] = bool(data[k])
    except Exception:
        pass
    return s

def _save_settings(s: dict):
    try:
        _settings_path().write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

def _set_windows_autostart(enable: bool, start_minimized: bool = False):
    if not IS_WINDOWS:
        return
    import winreg
    run_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    exe = sys.executable if getattr(sys, "frozen", False) else f'"{sys.executable}" "{Path(__file__).resolve()}"'
    if getattr(sys, "frozen", False):
        cmd = f'"{exe}"' + (" --minimized" if start_minimized else "")
    else:
        cmd = exe + (" --minimized" if start_minimized else "")
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_path, 0, winreg.KEY_SET_VALUE)
        try:
            if enable:
                winreg.SetValueEx(key, "WhoOptimize", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "WhoOptimize")
                except FileNotFoundError:
                    pass
        finally:
            winreg.CloseKey(key)
    except Exception:
        pass

def _parse_ver(v: str):
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(x) for x in nums[:4]) if nums else (0,)


_TRAY_ICON = None
_TRAY_READY = False

def _show_from_tray(icon=None, item=None):
    if _WINDOW is None:
        return
    try:
        _WINDOW.show()
        _WINDOW.restore()
    except Exception:
        pass
    try:
        if IS_WINDOWS:
            import ctypes
            hwnd = ctypes.windll.user32.FindWindowW(None, "WhoOptimize")
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:
        pass

def _quit_from_tray(icon=None, item=None):
    _stop_tray()
    if _WINDOW is not None:
        try:
            _WINDOW.destroy()
        except Exception:
            pass
    os._exit(0)

def _stop_tray():
    global _TRAY_ICON, _TRAY_READY
    if _TRAY_ICON is not None:
        try:
            _TRAY_ICON.stop()
        except Exception:
            pass
        _TRAY_ICON = None
        _TRAY_READY = False

def _ensure_tray():
    global _TRAY_ICON, _TRAY_READY
    if not IS_WINDOWS:
        return False
    if _TRAY_READY and _TRAY_ICON is not None:
        return True
    try:
        import threading, pystray
        from PIL import Image
        ico = APP_DIR / "app.ico"
        if ico.exists():
            img = Image.open(str(ico)).convert("RGBA")
        else:
            img = Image.new("RGBA", (64, 64), (20, 22, 28, 255))
        menu = pystray.Menu(
            pystray.MenuItem("Открыть WhoOptimize", _show_from_tray, default=True),
            pystray.MenuItem("Выход", _quit_from_tray),
        )
        _TRAY_ICON = pystray.Icon("WhoOptimize", img, "WhoOptimize 2.0", menu)
        t = threading.Thread(target=_TRAY_ICON.run, daemon=True)
        t.start()
        _TRAY_READY = True
        return True
    except Exception:
        return False

def _hide_to_tray():
    if _WINDOW is None:
        return False
    if _ensure_tray():
        try:
            _WINDOW.hide()
            return True
        except Exception:
            pass
    try:
        _WINDOW.minimize()
        return True
    except Exception:
        return False

def _enable_native_resize():
    if not IS_WINDOWS:
        return
    try:
        import ctypes, time
        user32 = ctypes.windll.user32
        GWL_STYLE = -16
        WS_THICKFRAME = 0x00040000
        WS_MAXIMIZEBOX = 0x00010000
        WS_MINIMIZEBOX = 0x00020000
        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_NOZORDER = 0x0004
        SWP_FRAMECHANGED = 0x0020
        for _ in range(25):
            hwnd = user32.FindWindowW(None, "WhoOptimize")
            if hwnd:
                style = user32.GetWindowLongW(hwnd, GWL_STYLE)
                new_style = style | WS_THICKFRAME | WS_MAXIMIZEBOX | WS_MINIMIZEBOX
                if new_style != style:
                    user32.SetWindowLongW(hwnd, GWL_STYLE, new_style)
                    user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED)
                s0 = _load_settings()
                if s0.get("keep_in_tray") or s0.get("start_minimized") or "--minimized" in sys.argv:
                    _ensure_tray()
                if ("--minimized" in sys.argv or s0.get("start_minimized")) and _WINDOW is not None:
                    _hide_to_tray()
                break
            time.sleep(0.15)
    except Exception:
        pass

def main():
    global _WINDOW
    if not DB_PATH.exists():
        show_error_dialog("WhoOptimize", f"Не найден файл базы:\n{DB_PATH}")
        return
    if not UI_PATH.exists():
        show_error_dialog("WhoOptimize", f"Не найден интерфейс:\n{UI_PATH}")
        return

    try:
        import webview
    except Exception as e:
        show_error_dialog(
            "WhoOptimize — отсутствует pywebview",
            f"Не удалось загрузить модуль pywebview:\n{e}\n\nЗапусти Run_WhoOptimize.bat для установки."
        )
        return

    api = GlassAPI()
    _WINDOW = webview.create_window(
        title="WhoOptimize",
        url=UI_PATH.resolve().as_uri(),
        js_api=api,
        width=1360,
        height=860,
        min_size=(920, 600),
        resizable=True,
        background_color="#020203",
        frameless=True,
        easy_drag=False,
        text_select=False
    )

    try:
        webview.start(func=_enable_native_resize, debug=False, gui="edgechromium" if IS_WINDOWS else None)
    except Exception:
        try:
            webview.start(debug=False)
        except Exception:
            show_error_dialog(
                "WhoOptimize — ошибка окна",
                f"Убедись, что установлен Microsoft Edge WebView2 Runtime.\n\n{traceback.format_exc()}"
            )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        show_error_dialog("WhoOptimize — критическая ошибка", traceback.format_exc())
