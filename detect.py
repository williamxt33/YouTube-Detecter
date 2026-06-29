import sys
import subprocess
import datetime
import time
import tkinter as tk
from tkinter import messagebox
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import WebDriverException
import pygetwindow as gw
import threading
from video_classifier import analyze_content
from data_files import read_json, write_json, ensure_data_files


def debug_print(*args, **kwargs):
    if getattr(sys, 'frozen', False):
        return
    print(*args, **kwargs)


class WatchTimeTracker:
    def __init__(self):
        ensure_data_files()
        self.today = datetime.date.today().isoformat()

        self.today_watch_time = read_json("daily_watch_time.json")
        if self.today_watch_time.get("date") != self.today:
            self.today_watch_time = self.reset_daily_watch_time()

        self.set_yt_limit()

        self.relax_time = read_json("times_remain.json")["relax_time"]
        self.warning_shown = False
        self.in_warning_period = False
        self.driver = None
        self.is_breaktime_start = False
        self.current_page = None

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.attributes("-topmost", True)

    def reset_daily_watch_time(self):
        return {
            "date": self.today,
            "total_time": 0,
            "educational": 0,
            "entertainment": 0,
            "musical": 0
        }

    def set_yt_limit(self):
        data = read_json("setting.json")
        self.youtube_limit = data["max_watch_duration"]
        self.breaktime = data["break_duration"]

    def show_warning(self, text, mode):
        if not self.warning_shown:
            self.warning_shown = True
            self.in_warning_period = True

            def show_and_return_focus():
                if mode == "warning":
                    messagebox.showwarning("warning", text)
                else:
                    messagebox.showinfo("notice", text)
                chrome = gw.getWindowsWithTitle("YouTube - Google Chrome")
                if chrome:
                    chrome[0].activate()
                self.in_warning_period = False

            threading.Thread(target=show_and_return_focus, daemon=True).start()

    def seconds_to_hms(self, seconds):
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        return h, m, s

    def is_driver_alive(self):
        try:
            _ = self.driver.title
            return True
        except Exception:
            return False

    def connect_to_chrome(self):
        try:
            if self.driver:
                try:
                    self.driver.quit()
                except Exception:
                    pass
            chrome_options = Options()
            chrome_options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
            self.driver = webdriver.Chrome(options=chrome_options)
            debug_print("Connect to Chrome")
            return True
        except WebDriverException as e:
            debug_print("Failed to connect chrome, make sure remote-debug mode is on")
            debug_print(f"Error:{e}")
            return False

    def save_daily_data(self):
        today_data = {
            "date": self.today,
            "total":self.today_watch_time["total_time"],
            "educational": self.today_watch_time["educational"],
            "entertainment": self.today_watch_time["entertainment"],
            "musical": self.today_watch_time["musical"]
        }

        try:
            data = read_json("watch_data.json")
            found = False
            for entry in data:
                if entry["date"] == self.today:
                    entry.update(today_data)
                    found = True
                    break
            if not found:
                data.append(today_data)

            write_json("watch_data.json", data)
        except Exception as e:
            debug_print(f"Failed to save watch_data.json :{e}")

        try:
            write_json("daily_watch_time.json", self.today_watch_time)
        except Exception as e:
            debug_print(f"Failed to save daily_watch_time.json :{e}")

    def get_current_youtube_page(self):
        if not self.is_driver_alive():
            self.connect_to_chrome()
        try:
            current_title = gw.getActiveWindow().title
            targets = self.driver.execute_cdp_cmd("Target.getTargets", {})

            for t in targets.get("targetInfos", []):
                if t.get("type") == "page" and "youtube.com" in t.get("url", ""):
                    url = t["url"]
                    title = t.get("title", "")
                    if title and current_title and (title in current_title or current_title in title):
                        if "youtube.com/shorts/" in url:
                            self.current_page = t["targetId"]
                            return t, "entertainment"
                        elif "https://www.youtube.com/" == url:
                            return t, None
                        else:
                            page_type = analyze_content(url)
                            if page_type == "entertainment":
                                self.current_page = t["targetId"]
                            return t, page_type
        except Exception as e:
            debug_print(f"Error：{e}")
        return None, None

    def start_watch_timer(self):
        data = read_json("times_remain.json")
        self.restriction_end_time = datetime.datetime.fromisoformat(data["break_until"])

        if self.restriction_end_time > datetime.datetime.now():
            self.youtube_limit = 1
            threading.Thread(target=self.start_break_time, daemon=True).start()

        while True:
            time.sleep(1)
            target, page_type = self.get_current_youtube_page()
            if target and ("https://www.youtube.com" in target["url"]):
                self.today_watch_time["total_time"] += 1

                if page_type in self.today_watch_time:
                    self.today_watch_time[page_type] += 1

                if self.today_watch_time["total_time"] % 10 == 0:
                    self.save_daily_data()

                h, m, s = self.seconds_to_hms(self.today_watch_time["total_time"])
                debug_print(f"Total Watch Time：{h} hour {m} min {s} sec | Category：{page_type}")
                debug_print(self.today_watch_time)

                if page_type == "entertainment":
                    self.relax_time += 1

                    if self.relax_time % 10 == 0:
                        data = read_json("times_remain.json")
                        data["relax_time"] = self.relax_time
                        write_json("times_remain.json", data)

                    h2, m2, s2 = self.seconds_to_hms(self.relax_time)
                    debug_print(f"Relaxed Time {h2} hour {m2} min {s2} sec")

                    if self.youtube_limit > 1:
                        if self.relax_time == self.youtube_limit - 5:
                            self.root.after(0, lambda: self.show_warning("YouTube will be closed in 5 seconds！", "warning"))
                    else:
                        self.root.after(0, lambda: self.show_warning("Cant wantch YT during break time!", "warning"))

                    if self.relax_time >= self.youtube_limit:
                        try:
                            self.youtube_limit = 0.1
                            res = self.driver.execute_cdp_cmd("Target.closeTarget", {"targetId": self.current_page})
                            if res.get("success", False):
                                debug_print(f"Closed Tabs：{self.current_page}")
                            self.current_page = None
                            if not self.is_breaktime_start:
                                threading.Thread(target=self.start_break_time, daemon=True).start()
                        except Exception as e:
                            debug_print(f"Failed to Close：{e}")

                        self.relax_time = 0
                        self.warning_shown = False
                        self.in_warning_period = False
                else:
                    self.warning_shown = False
                    self.in_warning_period = False
            else:
                debug_print("Not a YouTube tab or none detected.")
                if not self.in_warning_period:
                    self.warning_shown = False

    def start_break_time(self):
        self.is_breaktime_start = True

        if self.restriction_end_time < datetime.datetime.now():
            self.restriction_end_time = datetime.datetime.now() + datetime.timedelta(seconds=self.breaktime)

        write_json("times_remain.json", {
            "break_until": self.restriction_end_time.isoformat(),
            "relax_time": self.relax_time
        })

        while datetime.datetime.now() < self.restriction_end_time:
            remaining = int((self.restriction_end_time - datetime.datetime.now()).total_seconds())
        
            time.sleep(1)
            debug_print(f"Break Time Count Down：{remaining} Sec")
        
        self.set_yt_limit()
        self.is_breaktime_start = False
        debug_print("Break Time Over, You can keep watching YouTube！")
        self.root.after(0, lambda: self.show_warning("break time over, you can watch now！", "info"))

    def kill_chromedriver(self):
        if sys.platform.startswith('win'):
            try:
                subprocess.run(['taskkill', '/F', '/IM', 'chromedriver.exe'], 
                            capture_output=True, check=False)
            except Exception as e:
                pass
        else:
            try:
                subprocess.run(['pkill', '-f', 'chromedriver'], check=False)
            except Exception as e:
                pass

    def run(self):
        self.kill_chromedriver()
        debug_print("Start montoring YouTube...")
        if not self.connect_to_chrome():
            return
        threading.Thread(target=self.start_watch_timer, daemon=True).start()

if __name__ == '__main__':
    tracker = WatchTimeTracker()
    tracker.run()
    tracker.root.mainloop()
