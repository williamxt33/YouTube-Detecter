import customtkinter as ctk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from tkinter import messagebox
from datetime import datetime
import matplotlib.dates as mdates
import time
from mail_sender import send
import sys
from data_files import read_json, write_json, ensure_data_files

BG        = "#FFFFFF"   
SURFACE   = "#F2F4F7"   
SURFACE_2 = "#E9ECF1"  
BORDER    = "#D0D5DD"  
ACCENT    = "#007BFF"  
TEXT      = "#1A1D27"  
MUTED     = "#667085"  

C_EDU   = "#2a78d6"    
C_ENT   = "#1baf7a"     
C_MUS   = "#eda100"     
C_TOTAL = "#4a3aa7"    

ACCENT_HOVER = "#3395FF"  
FONT   = "Segoe UI"      
RADIUS = 12              

TAB_ACTIVE         = "#1F2937"  
TAB_ACTIVE_HOVER   = "#111827"  
TAB_INACTIVE_HOVER = "#EDEFF3"  


ensure_data_files()

watch_data = read_json("watch_data.json")
settings = read_json("setting.json")
break_end = read_json("times_remain.json")



class ScrollableFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)

class WatchTrackerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Watch Time Tracker")
        self.geometry("900x700")
        self.configure(fg_color=BG)

        self.create_widgets()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def create_widgets(self):
        top_frame = ctk.CTkFrame(self, fg_color=BG)
        top_frame.pack(side="top", fill="x", padx=20, pady=(20, 10))

        btn_style = dict(corner_radius=RADIUS, border_color=BORDER,
                         font=ctk.CTkFont(family=FONT, size=14, weight="bold"), width=120, height=38)
        self.btn_dashboard = ctk.CTkButton(top_frame, text="Dashboard", command=self.show_dashboard, **btn_style)
        self.btn_dashboard.pack(side="left", padx=(0, 12))
        self.btn_settings = ctk.CTkButton(top_frame, text="Settings", command=self.show_settings, **btn_style)
        self.btn_settings.pack(side="left")
        self._set_active_tab("dashboard")

        self.container = ctk.CTkFrame(self, fg_color=BG)
        self.container.pack(expand=True, fill="both", padx=20, pady=10)

        self.scrollable_frame = ScrollableFrame(self.container, fg_color=BG)
        self.scrollable_frame.pack(expand=True, fill="both")

        self.dashboard_frame = DashboardFrame(self.scrollable_frame)
        self.settings_frame = SettingsFrame(self.scrollable_frame, self)

        self.dashboard_frame.pack(expand=True, fill="both")
        self.settings_frame.pack_forget()

    def _tab_style(self, is_active):
        if is_active:
            return dict(fg_color=TAB_ACTIVE, hover_color=TAB_ACTIVE_HOVER,
                        text_color="#FFFFFF", border_width=0)
        return dict(fg_color="transparent", hover_color=TAB_INACTIVE_HOVER,
                    text_color=TEXT, border_width=1, border_color=BORDER)

    def _set_active_tab(self, active):
        is_dash = active == "dashboard"
        self.btn_dashboard.configure(**self._tab_style(is_dash))
        self.btn_settings.configure(**self._tab_style(not is_dash))

    def show_dashboard(self):
        self._set_active_tab("dashboard")
        self.settings_frame.pack_forget()
        self.dashboard_frame.update_charts()
        self.dashboard_frame.pack(expand=True, fill="both")

    def show_settings(self):
        def on_success():
            self._set_active_tab("settings")
            self.dashboard_frame.pack_forget()
            self.settings_frame.load_settings()
            self.settings_frame.pack(expand=True, fill="both")

        def on_cancel():
            pass

        pwd_dialog = PasswordDialog(self, on_success=on_success, on_cancel=on_cancel)
        pwd_dialog.grab_set()  

    def on_close(self):
        print("App closing...")
        
        plt.close('all')

        self.quit()
        self.destroy()

        sys.exit()


class DashboardFrame(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent)

        self.configure(fg_color=BG)
        self.title = ctk.CTkLabel(self, text="Watch Time", font=ctk.CTkFont(family=FONT, size=28, weight="bold"), text_color=TEXT)

        self.top_display = ctk.CTkFrame(self, fg_color=BG)
        self.count_down = ctk.CTkFrame(self, corner_radius=RADIUS, border_width=1, border_color=BORDER, fg_color=SURFACE)
        self.wrapper_frame1 = ctk.CTkFrame(self, corner_radius=RADIUS, border_width=1, border_color=BORDER, fg_color=SURFACE)
        self.wrapper_frame2 = ctk.CTkFrame(self, corner_radius=RADIUS, border_width=1, border_color=BORDER, fg_color=SURFACE)

        self.break_end = datetime.fromisoformat(break_end["break_until"])

        
        self.fig_pie, self.ax_pie = plt.subplots(figsize=(7, 4))
        self.canvas_pie = FigureCanvasTkAgg(self.fig_pie, self.wrapper_frame1)
        self.canvas_pie.get_tk_widget().pack(side="top", pady=15, fill="x")

        self.fig_line, self.ax_line = plt.subplots(figsize=(7, 4))
        self.canvas_line = FigureCanvasTkAgg(self.fig_line, self.wrapper_frame2)
        self.canvas_line.get_tk_widget().pack(side="top", pady=15, fill="x")

        self.dates = []
        self.update_top_display()
        self.break_time_count_down()
        self.update_charts()
        self.restrict_pan_and_zoom()

        self.title.pack(pady=20)
        self.top_display.pack(pady=10)
        self.count_down.pack(fill="x",padx=250, pady=25)
        self.wrapper_frame1.pack(expand=True, fill="x", padx=80, pady=20)
        self.wrapper_frame2.pack(expand=True, fill="x", padx=80, pady=20)

        self.drag_hint_label = ctk.CTkLabel(
            self.wrapper_frame2, 
            text="left mouse: drag  |  right mouse: zoom", 
            font=ctk.CTkFont(size=13), 
            text_color=MUTED
        )
        self.drag_hint_label.pack(pady=5)  

    def calculate_streak(self, watch_data):
        dates = sorted([datetime.strptime(d["date"], "%Y-%m-%d") for d in watch_data])
        streak = 1
        max_streak = 1
        for i in range(1, len(dates)):
            diff = (dates[i] - dates[i - 1]).days
            if diff == 1:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 1
        return max_streak
    
    def update_top_display(self):
        titles = ["Total", "Average", "Streak", "Days"]
        days_watch = len(watch_data)

        if days_watch == 0:
            total_time = 0
            average_time = 0
            streaks = 0
        else:
            total_time = round(sum(d["total"] for d in watch_data) /60 /60, 2)
            average_time = round(total_time / days_watch, 2)
            streaks = self.calculate_streak(watch_data)

        values = [f"{total_time}h", f"{average_time}h / day", f"{streaks} days", f"{days_watch} days"]

        top_center_frame = ctk.CTkFrame(self.top_display, fg_color=BG)
        top_center_frame.pack()

        for title, value in zip(titles, values):
            frame = ctk.CTkFrame(top_center_frame, corner_radius=RADIUS, fg_color=SURFACE_2, width=150, height=90)
            frame.pack(side="left", padx=12, pady=10)
            frame.pack_propagate(False)
            ctk.CTkLabel(frame, text=title.upper(), font=ctk.CTkFont(family=FONT, size=12, weight="bold"), text_color=MUTED).pack(pady=(20, 4))
            ctk.CTkLabel(frame, text=value, font=ctk.CTkFont(family=FONT, size=18, weight="bold"), text_color=TEXT).pack()

    def break_time_count_down(self):

        

        title_label = ctk.CTkLabel(
            self.count_down,
            text="Break Time Countdown",
            font=ctk.CTkFont(family=FONT, size=22, weight="bold"),
            text_color=MUTED
        )
        title_label.pack(pady=(24, 8))

        self.timer_label = ctk.CTkLabel(
            self.count_down,
            text="00:05:00",
            font=ctk.CTkFont(family=FONT, size=52, weight="bold"),
            text_color=TEXT
        )
        self.timer_label.pack(pady=8)

        self.progress = ctk.CTkProgressBar(
            self.count_down,
            width=340,
            height=14,
            corner_radius=RADIUS,
            progress_color=ACCENT,
            fg_color=SURFACE_2
        )

        self.clock_label = ctk.CTkLabel(
            self.count_down,
            text=f"Restriction Until: {self.break_end.strftime('%H:%M')}",
            font=ctk.CTkFont(family=FONT, size=16, weight="bold"),
            text_color=MUTED
        )

        self.progress.set(0.0)
        self.progress.pack(pady=18)
        self.clock_label.pack(pady=(0, 22))

        self.update_countdown()
        

  


    def update_countdown(self):
        remaining = int((self.break_end - datetime.now()).total_seconds())
        if remaining < 0:
            remaining = 0

        mins, secs = divmod(remaining, 60)
        hours, mins = divmod(mins, 60)
        self.timer_label.configure(text=f"{hours:02}:{mins:02}:{secs:02}")


        break_duration = settings["break_duration"]
        if break_duration > 0:
            progress_value = 1 - (remaining / break_duration)
        else:
            progress_value = 1



        self.progress.set(progress_value)

        if remaining > 0:
            self.count_down.after(1000, self.update_countdown)
        else:
            self.timer_label.configure(text="No Active Restriction", font=ctk.CTkFont(family=FONT, size=30, weight="bold"))
            self.clock_label.pack_forget()
            self.progress.pack_forget()

    def update_charts(self):
        total_edu = sum(d["educational"] for d in watch_data)
        total_ent = sum(d["entertainment"] for d in watch_data)
        total_mus = sum(d["musical"] for d in watch_data)

        self.ax_pie.clear()
        labels = ['Educational', 'Entertainment', 'Musical']
        sizes = [total_edu, total_ent, total_mus]
        colors = [C_EDU, C_ENT, C_MUS]

        if sum(sizes) == 0:
            self.ax_pie.text(0.5, 0.5, "No data yet", ha="center", va="center", color=TEXT, fontsize=16)
        else:
            self.ax_pie.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=140, colors=colors, textprops={'color': TEXT, 'fontsize': 14})


        self.ax_pie.set_title("Video Category Ratio", color=TEXT,fontsize=21,pad=10)

        self.ax_line.clear()
        self.dates = [datetime.strptime(d["date"], "%Y-%m-%d") for d in watch_data]
        entertainment_times = [d["entertainment"] / 60  for d in watch_data]
        educational_times = [d["educational"] / 60 for d in watch_data]
        musical_times = [d["musical"] / 60 for d in watch_data]
        total_times = [d["total"] / 60 for d in watch_data]

        self.ax_line.plot(self.dates, entertainment_times, marker='o', color=C_ENT, label='Entertainment')
        self.ax_line.plot(self.dates, educational_times, marker='s', color=C_EDU, label='Educational')
        self.ax_line.plot(self.dates, musical_times, marker='^', color=C_MUS, label='Musical')
        self.ax_line.plot(self.dates, total_times, marker='*', color=C_TOTAL, label='Total')


        self.ax_line.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
        self.ax_line.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=7))
        self.ax_line.set_title("Watch Time Trend by Category (minutes)", color=TEXT, fontsize=21)
        self.ax_line.set_ylabel("Minutes", color=TEXT)
        self.ax_line.legend(facecolor=SURFACE, edgecolor=BORDER, labelcolor=TEXT)
        self.ax_line.grid(True, linestyle='--', alpha=0.5)
        self.fig_pie.patch.set_facecolor(SURFACE)
        self.canvas_pie.get_tk_widget().pack(side="top", pady=(80, 10)) 
        self.fig_line.patch.set_facecolor(SURFACE)

        self.ax_line.set_facecolor(SURFACE)
        self.ax_pie.set_facecolor(SURFACE)

        self.canvas_pie.get_tk_widget().configure(bg=SURFACE, highlightthickness=0)
        self.canvas_line.get_tk_widget().configure(bg=SURFACE, highlightthickness=0)

        for label in self.ax_line.get_xticklabels() + self.ax_line.get_yticklabels():
            label.set_color(TEXT)

        if len(self.dates) >= 6:
            self.ax_line.set_xlim(mdates.date2num(self.dates[-2]), mdates.date2num(self.dates[-1]))
        elif self.dates:
            self.ax_line.set_xlim(mdates.date2num(self.dates[0]), mdates.date2num(self.dates[-1]))

        self.canvas_pie.draw()
        self.canvas_line.draw()
    def set_cursor_behavior(self):

        canvas_widget = self.canvas_line.get_tk_widget()

        def on_enter(event):
            canvas_widget.config(cursor="fleur")

        def on_leave(event):
            canvas_widget.config(cursor="arrow")

        canvas_widget.bind("<Enter>", on_enter)
        canvas_widget.bind("<Leave>", on_leave)



    

    def restrict_pan_and_zoom(self):
        self._press_event = None
        self._xlim_on_press = None
        self._ylim_on_press = None
        self._last_draw_time = 0
        self._zoom_on_press = None
        self._mode = None  

        def on_press(event):
            if event.inaxes != self.ax_line:
                return
            if event.button == 1: 
                self._mode = 'pan'
                self._press_event = event
                self._xlim_on_press = self.ax_line.get_xlim()
                self._ylim_on_press = self.ax_line.get_ylim()
            elif event.button == 3:  
                self._mode = 'zoom'
                self._zoom_on_press = event
                self._xlim_on_press = self.ax_line.get_xlim()

        def on_release(event):
            self._mode = None
            self._press_event = None
            self._zoom_on_press = None
            self._xlim_on_press = None
            self._ylim_on_press = None

        def on_motion(event):
            if event.inaxes != self.ax_line:
                return
            now = time.time()
            if now - self._last_draw_time < 0.05:
                return

            if self._mode == 'pan' and self._press_event:
                dx = event.xdata - self._press_event.xdata
                new_xlim = (self._xlim_on_press[0] - dx, self._xlim_on_press[1] - dx)

                total_range = self._xlim_on_press[1] - self._xlim_on_press[0]
                min_limit = mdates.date2num(self.dates[0])
                max_limit = mdates.date2num(self.dates[-1])

                if new_xlim[0] < min_limit:
                    new_xlim = (min_limit, min_limit + total_range)
                if new_xlim[1] > max_limit:
                    new_xlim = (max_limit - total_range, max_limit)

                self.ax_line.set_xlim(new_xlim)
                self.ax_line.set_ylim(self._ylim_on_press)  # 鎖定 Y 軸
                self.canvas_line.draw_idle()
                self._last_draw_time = now

            elif self._mode == 'zoom' and self._zoom_on_press:
                dx = event.xdata - self._zoom_on_press.xdata
                if dx == 0:
                    return

                cur_xlim = self._xlim_on_press
                center = (cur_xlim[0] + cur_xlim[1]) / 2
                cur_range = cur_xlim[1] - cur_xlim[0]


                scale_factor = 1 - dx * 0.5

                min_range = 3
                max_range = 10

                new_range = cur_range * scale_factor
                if new_range < min_range:
                    new_range = min_range
                elif new_range > max_range:
                    new_range = max_range

                new_xlim = (center - new_range / 2, center + new_range / 2)

                min_limit = mdates.date2num(self.dates[0])
                max_limit = mdates.date2num(self.dates[-1])
                if new_xlim[0] < min_limit:
                    new_xlim = (min_limit, min_limit + new_range)
                if new_xlim[1] > max_limit:
                    new_xlim = (max_limit - new_range, max_limit)

                self.ax_line.set_xlim(new_xlim)
                self.ax_line.set_ylim(self._ylim_on_press)
                self.canvas_line.draw_idle()
                self._last_draw_time = now
            

        self.canvas_line.mpl_connect('button_press_event', on_press)
        self.canvas_line.mpl_connect('button_release_event', on_release)
        self.canvas_line.mpl_connect('motion_notify_event', on_motion)

        self.set_cursor_behavior()

    


class PasswordDialog(ctk.CTkToplevel):
    def __init__(self, parent, on_success, on_cancel):
        super().__init__(parent)
        self.transient(parent)             
        self.lift()                        
        self.attributes("-topmost", True)   
        self.after(100, self.focus_force)
        self.title("Please enter password")
        self.geometry("350x200")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.on_success = on_success
        self.on_cancel = on_cancel

        self.label = ctk.CTkLabel(self, text="Please enter password:", font=ctk.CTkFont(family=FONT, size=15, weight="bold"), text_color=TEXT)
        self.label.pack(pady=(22, 10))

        self.password_var = ctk.StringVar()
        self.entry = ctk.CTkEntry(self, textvariable=self.password_var, show="*", width=220, height=36, corner_radius=RADIUS)
        self.entry.pack(pady=5)
        self.entry.focus()

        self.msg_label = ctk.CTkLabel(self, text="", text_color=C_ENT, font=ctk.CTkFont(family=FONT, size=12))
        self.msg_label.pack()

        button_frame = ctk.CTkFrame(self, fg_color=BG)
        button_frame.pack(pady=12)

        btn_style = dict(width=90, height=36, corner_radius=RADIUS, font=ctk.CTkFont(family=FONT, size=13, weight="bold"))
        self.btn_ok = ctk.CTkButton(button_frame, text="Confirm", command=self.check_password,
                                    fg_color=TAB_ACTIVE, hover_color=TAB_ACTIVE_HOVER, text_color="#FFFFFF", **btn_style)
        self.btn_ok.pack(side="left", padx=10)

        self.btn_cancel = ctk.CTkButton(button_frame, text="Cancel", command=self.cancel,
                                        fg_color="transparent", hover_color=TAB_INACTIVE_HOVER,
                                        text_color=TEXT, border_width=1, border_color=BORDER, **btn_style)
        self.btn_cancel.pack(side="left", padx=10)

        self.bind("<Return>", lambda e: self.check_password())

        self.after(100, self.window_center)

        pw = send()

        if pw is None:
            self.msg_label.configure(text="couldn't send password, check network")
            self.correct_password = None
        else:
            self.correct_password = pw.replace(" ","")
        print(self.correct_password)

    def window_center(self):
        self.update_idletasks()
        window_width = self.winfo_width()
        window_height = self.winfo_height()
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        new_width = window_width - 100
        new_height = window_height - 200
        x = int((screen_width / 2) - (new_width / 2))
        y = int((screen_height / 2) - (new_height / 2))

        self.geometry(f"{350}x{200}+{x}+{y}")

    def check_password(self):

        if self.password_var.get() == self.correct_password:
            self.on_success()
            self.destroy()
        else:
            self.msg_label.configure(text="Wrong password, please enter again")
            self.password_var.set("")
            self.entry.focus()

    def cancel(self):
        self.on_cancel()
        self.destroy()


class SettingsFrame(ctk.CTkFrame):
    def __init__(self, parent, root):
        super().__init__(parent, fg_color=BG)
        self.root = root

        ctk.CTkLabel(self, text="Settings", font=ctk.CTkFont(family=FONT, size=24, weight="bold"), text_color=TEXT).pack(pady=(20, 18))

        label_font = ctk.CTkFont(family=FONT, size=14)

        self.watch_duration_var = ctk.IntVar()
        watch_frame = ctk.CTkFrame(self, corner_radius=RADIUS, fg_color=SURFACE)
        watch_frame.pack(pady=8, padx=40, fill="x")
        ctk.CTkLabel(watch_frame, text="Max Watch Duration (minutes): ", font=label_font, text_color=TEXT).pack(side="left", padx=15, pady=12)
        self.watch_duration_entry = ctk.CTkEntry(watch_frame, width=70, height=34, corner_radius=RADIUS, textvariable=self.watch_duration_var)
        self.watch_duration_entry.pack(side="left", padx=(0, 15))

        self.break_duration_var = ctk.IntVar()
        break_frame = ctk.CTkFrame(self, corner_radius=RADIUS, fg_color=SURFACE)
        break_frame.pack(pady=8, padx=40, fill="x")
        ctk.CTkLabel(break_frame, text="Break Duration (minutes): ", font=label_font, text_color=TEXT).pack(side="left", padx=15, pady=12)
        self.break_duration_entry = ctk.CTkEntry(break_frame, width=70, height=34, corner_radius=RADIUS, textvariable=self.break_duration_var)
        self.break_duration_entry.pack(side="left", padx=(0, 15))

        ctk.CTkButton(self, text="Save Settings", command=self.save_settings, corner_radius=RADIUS, border_color=BORDER, font=ctk.CTkFont(family=FONT, size=14, weight="bold"), width=120, height=38 ,fg_color=TAB_ACTIVE, text_color="#fff", border_width=0, hover_color=TAB_ACTIVE_HOVER).pack(pady=25)

    def load_settings(self):
        self.watch_duration_var.set(int(settings["max_watch_duration"] / 60))
        self.break_duration_var.set(int(settings["break_duration"] / 60))

    def save_settings(self):
        try:
            watch_val = int(self.watch_duration_entry.get())
            break_val = int(self.break_duration_entry.get())
            settings["max_watch_duration"] = watch_val * 60
            settings["break_duration"] = break_val * 60

            write_json("setting.json", settings)

            messagebox.showinfo("Success", "Settings saved!")
        except ValueError:
            messagebox.showerror("Error", "Please enter valid integers!")

if __name__ == "__main__":
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")

    app = WatchTrackerApp()
    app.update()

    window_width = app.winfo_width()
    window_height = app.winfo_height()
    screen_width = app.winfo_screenwidth()
    screen_height = app.winfo_screenheight()
    x = int((screen_width / 2) - ((window_width - 100) / 2))
    y = int((screen_height / 2) - ((window_height - 200) / 2))
    app.geometry(f"{window_width - 100}x{window_height - 200}+{x}+{y}")

    app.mainloop()
