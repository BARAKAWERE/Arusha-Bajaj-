import time
import threading
import psutil
from memory_rag import TZCOMemoryDB

_WATCHDOG_THREAD = None
_WATCHDOG_RUNNING = False
_LAST_ALERT_TIMES = {}

def _should_alert(key: str, cooldown_sec: int = 180) -> bool:
    now = time.time()
    last = _LAST_ALERT_TIMES.get(key, 0)
    if now - last >= cooldown_sec:
        _LAST_ALERT_TIMES[key] = now
        return True
    return False

def _watchdog_loop(interval_sec: int = 20):
    global _WATCHDOG_RUNNING
    db = TZCOMemoryDB()
    while _WATCHDOG_RUNNING:
        try:
            cpu = psutil.cpu_percent(interval=1)
            ram = psutil.virtual_memory().percent
            if cpu > 90.0 and _should_alert("high_cpu"):
                db.log_watchdog_alert("HIGH", "Resource Spike", f"CPU usage surged to {cpu}%.")
            if ram > 90.0 and _should_alert("high_ram"):
                db.log_watchdog_alert("HIGH", "Memory Pressure", f"RAM usage reached {ram}%.")

            for p in psutil.process_iter(["pid", "name", "exe"]):
                try:
                    exe = (p.info.get("exe") or "").lower()
                    if "\\temp\\" in exe or "\\appdata\\local\\temp\\" in exe:
                        key = f"temp_proc_{p.info['name']}_{p.info['pid']}"
                        if _should_alert(key, cooldown_sec=600):
                            db.log_watchdog_alert(
                                "CRITICAL",
                                "Suspicious Temp Process",
                                f"Process '{p.info['name']}' (PID {p.info['pid']}) executing from Temp directory: {exe}"
                            )
                except Exception:
                    continue
        except Exception:
            pass
        time.sleep(interval_sec)

def start_background_watchdog(interval_sec: int = 20) -> str:
    global _WATCHDOG_THREAD, _WATCHDOG_RUNNING
    if _WATCHDOG_RUNNING and _WATCHDOG_THREAD and _WATCHDOG_THREAD.is_alive():
        return "24/7 Real-Time Watchdog is already active in the background."
    _WATCHDOG_RUNNING = True
    _WATCHDOG_THREAD = threading.Thread(target=_watchdog_loop, args=(interval_sec,), daemon=True)
    _WATCHDOG_THREAD.start()
    return f"24/7 Real-Time Background Watchdog started (scanning every {interval_sec}s)."

def stop_background_watchdog() -> str:
    global _WATCHDOG_RUNNING
    _WATCHDOG_RUNNING = False
    return "24/7 Real-Time Background Watchdog stopped."

def is_watchdog_active() -> bool:
    return bool(_WATCHDOG_RUNNING and _WATCHDOG_THREAD and _WATCHDOG_THREAD.is_alive())
