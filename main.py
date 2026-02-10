import tkinter as tk
from tkinter import messagebox, filedialog, ttk
import json
import time
import threading
from pynput import mouse, keyboard
import os
import sys
import ctypes
from PIL import Image, ImageDraw
import pystray

# Enable High DPI Awareness
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

class MouseActionRecorder:
    def __init__(self, root):
        self.root = root
        self.root.title("滑鼠鍵盤動作錄製神器")
        self.root.geometry("500x850")
        self.root.configure(bg="#f8f9fa")
        self.root.protocol('WM_DELETE_WINDOW', self.withdraw_window)

        # Variables
        self.recording = False
        self.playing = False
        self.actions = []
        self.start_time = 0
        self.loop_count = tk.IntVar(value=1) # 0 for infinite
        self.playback_speed = tk.DoubleVar(value=1.0)
        self.start_delay = tk.IntVar(value=3)
        self.is_transparent = tk.BooleanVar(value=False)
        self.record_kb = tk.BooleanVar(value=True)
        self.action_count = tk.IntVar(value=0)

        self.mouse_listener = None
        self.key_listener = None
        self.tray_icon = None

        self.setup_ui()
        self.create_tray_icon()

    def setup_ui(self):
        style = ttk.Style()
        style.configure("TButton", font=("Microsoft JhengHei", 10))
        
        # 1. Footer (Pack first with side="bottom" to ensure it claims the bottom space)
        footer_frame = tk.Frame(self.root, bg="#f8f9fa")
        footer_frame.pack(side="bottom", fill="x")
        footer_label = tk.Label(footer_frame, text="Copyright © Liyuchiutiger Gongminshen", font=("Arial", 10, "bold"), bg="#f8f9fa", fg="#5a6268")
        footer_label.pack(pady=20)

        # 2. Header
        header_frame = tk.Frame(self.root, bg="#2c3e50", height=70)
        header_frame.pack(side="top", fill="x")
        
        header_label = tk.Label(header_frame, text="滑鼠鍵盤動作錄製神器", font=("Microsoft JhengHei", 16, "bold"), fg="white", bg="#2c3e50")
        header_label.pack(pady=20)

        # 3. Status & Counter
        status_frame = tk.Frame(self.root, bg="#f8f9fa")
        status_frame.pack(fill="x", padx=20, pady=10)
        
        self.status_var = tk.StringVar(value="狀態：就緒")
        tk.Label(status_frame, textvariable=self.status_var, font=("Microsoft JhengHei", 12), bg="#f8f9fa", fg="#2c3e50").pack(side="left")
        
        tk.Label(status_frame, text="已錄製動作：", font=("Microsoft JhengHei", 10), bg="#f8f9fa").pack(side="left", padx=(20, 0))
        tk.Label(status_frame, textvariable=self.action_count, font=("Microsoft JhengHei", 10, "bold"), bg="#f8f9fa", fg="#e74c3c").pack(side="left")

        # 4. Settings Section
        settings_labelframe = tk.LabelFrame(self.root, text=" 設定 ", font=("Microsoft JhengHei", 10, "bold"), bg="#f8f9fa", padx=15, pady=10)
        settings_labelframe.pack(fill="x", padx=20, pady=10)

        # Loop Setting
        tk.Label(settings_labelframe, text="重複次數 (0=無限):", bg="#f8f9fa").grid(row=0, column=0, sticky="w", pady=5)
        tk.Entry(settings_labelframe, textvariable=self.loop_count, width=10).grid(row=0, column=1, sticky="w", padx=10)

        # Speed Setting
        tk.Label(settings_labelframe, text="播放倍速 (0.5 - 5.0):", bg="#f8f9fa").grid(row=1, column=0, sticky="w", pady=5)
        tk.Spinbox(settings_labelframe, from_=0.5, to=5.0, increment=0.5, textvariable=self.playback_speed, width=9).grid(row=1, column=1, sticky="w", padx=10)

        # Delay Setting
        tk.Label(settings_labelframe, text="啟動延遲 (秒):", bg="#f8f9fa").grid(row=2, column=0, sticky="w", pady=5)
        tk.Entry(settings_labelframe, textvariable=self.start_delay, width=10).grid(row=2, column=1, sticky="w", padx=10)

        # Checkboxes
        tk.Checkbutton(settings_labelframe, text="錄製鍵盤按鍵", variable=self.record_kb, bg="#f8f9fa").grid(row=3, column=0, sticky="w", pady=5)
        tk.Checkbutton(settings_labelframe, text="錄製時半透明化", variable=self.is_transparent, bg="#f8f9fa", command=self.update_transparency).grid(row=3, column=1, sticky="w", pady=5)

        # 5. Control Buttons
        btn_frame = tk.Frame(self.root, bg="#f8f9fa")
        btn_frame.pack(pady=10)

        self.record_btn = tk.Button(btn_frame, text="開始錄製 (F9)", font=("Microsoft JhengHei", 12, "bold"), width=30, height=2, bg="#e74c3c", fg="white", command=self.toggle_record, relief="flat")
        self.record_btn.pack(pady=5)

        self.play_btn = tk.Button(btn_frame, text="開始播放 (F10)", font=("Microsoft JhengHei", 12, "bold"), width=30, height=2, bg="#2ecc71", fg="white", command=self.toggle_play, relief="flat")
        self.play_btn.pack(pady=5)

        # 6. File Operations
        file_frame = tk.Frame(self.root, bg="#f8f9fa")
        file_frame.pack(pady=10)
        
        self.save_btn = tk.Button(file_frame, text="💾 儲存錄影", font=("Microsoft JhengHei", 10), width=14, bg="#3498db", fg="white", command=self.save_actions, relief="flat")
        self.save_btn.grid(row=0, column=0, padx=5)

        self.load_btn = tk.Button(file_frame, text="📂 讀取錄影", font=("Microsoft JhengHei", 10), width=14, bg="#9b59b6", fg="white", command=self.load_actions, relief="flat")
        self.load_btn.grid(row=0, column=1, padx=5)

        # 7. Instructions
        instr_frame = tk.LabelFrame(self.root, text=" 快捷鍵說明 ", font=("Microsoft JhengHei", 9, "bold"), bg="#f8f9fa", padx=10, pady=5)
        instr_frame.pack(fill="x", padx=20, pady=10)
        
        instr_text = "F9: 開始/停止錄製\nF10: 開始/停止播放\nEsc: 強制停止播放 (播放中)"
        tk.Label(instr_frame, text=instr_text, font=("Microsoft JhengHei", 9), bg="#f8f9fa", justify="left").pack(anchor="w")

        # Hotkeys Listener
        self.kb_hotkey_listener = keyboard.Listener(on_press=self.on_hotkey)
        self.kb_hotkey_listener.start()

    def update_transparency(self):
        if self.recording and self.is_transparent.get():
            self.root.attributes("-alpha", 0.3)
        else:
            self.root.attributes("-alpha", 1.0)

    def on_hotkey(self, key):
        try:
            if key == keyboard.Key.f9:
                self.root.after(0, self.toggle_record)
            elif key == keyboard.Key.f10:
                self.root.after(0, self.toggle_play)
            elif key == keyboard.Key.esc and self.playing:
                self.playing = False
        except Exception:
            pass

    def toggle_record(self):
        if not self.recording:
            if self.playing: return
            self.actions = []
            self.action_count.set(0)
            self.start_time = time.time()
            self.recording = True
            self.record_btn.config(text="停止錄製 (F9)", bg="#c0392b")
            self.status_var.set("狀態：錄製中...")
            self.update_transparency()
            
            self.mouse_listener = mouse.Listener(on_click=self.on_click, on_move=self.on_move, on_scroll=self.on_scroll)
            self.mouse_listener.start()
            
            if self.record_kb.get():
                self.key_listener = keyboard.Listener(on_press=self.on_kb_press, on_release=self.on_kb_release)
                self.key_listener.start()
        else:
            self.recording = False
            self.record_btn.config(text="開始錄製 (F9)", bg="#e74c3c")
            self.status_var.set("狀態：錄製完成")
            self.update_transparency()
            if self.mouse_listener: self.mouse_listener.stop()
            if self.key_listener: self.key_listener.stop()

    def add_action(self, action):
        self.actions.append(action)
        self.action_count.set(len(self.actions))

    def on_move(self, x, y):
        if self.recording:
            self.add_action({'type': 'move', 'time': time.time() - self.start_time, 'x': x, 'y': y})

    def on_click(self, x, y, button, pressed):
        if self.recording:
            self.add_action({'type': 'click', 'time': time.time() - self.start_time, 'x': x, 'y': y, 'button': str(button), 'pressed': pressed})

    def on_scroll(self, x, y, dx, dy):
        if self.recording:
            self.add_action({'type': 'scroll', 'time': time.time() - self.start_time, 'x': x, 'y': y, 'dx': dx, 'dy': dy})

    def on_kb_press(self, key):
        if self.recording:
            self.add_action({'type': 'key_press', 'time': time.time() - self.start_time, 'key': self._key_to_dict(key)})

    def on_kb_release(self, key):
        if self.recording:
            self.add_action({'type': 'key_release', 'time': time.time() - self.start_time, 'key': self._key_to_dict(key)})

    def _key_to_dict(self, key):
        """Converts a key object to a serializable dictionary."""
        try:
            if hasattr(key, 'vk') and key.vk is not None:
                return {'vk': key.vk, 'str': str(key)}
            if hasattr(key, 'char') and key.char is not None:
                return {'char': key.char, 'str': str(key)}
            return {'str': str(key)}
        except Exception:
            return {'str': str(key)}

    def toggle_play(self):
        if not self.playing:
            if self.recording: return
            if not self.actions:
                messagebox.showwarning("警告", "沒有可播放的動作！")
                return
            
            self.playing = True
            self.play_btn.config(text="停止播放 (F10)", bg="#27ae60")
            threading.Thread(target=self.play_thread, daemon=True).start()
        else:
            self.playing = False
            self.play_btn.config(text="開始播放 (F10)", bg="#2ecc71")
            self.status_var.set("狀態：播放已停止")

    def play_thread(self):
        m_controller = mouse.Controller()
        k_controller = keyboard.Controller()
        
        delay = self.start_delay.get()
        for i in range(delay, 0, -1):
            if not self.playing: break
            self.root.after(0, lambda v=i: self.status_var.set(f"預備播放：{v} 秒..."))
            time.sleep(1)

        speed = max(0.1, self.playback_speed.get())
        loops = self.loop_count.get()
        current_loop = 0

        while self.playing:
            current_loop += 1
            loop_text = f"第 {current_loop} 次播放中..." if loops != 1 else "播放中..."
            self.root.after(0, lambda t=loop_text: self.status_var.set(f"狀態：{t}"))
            
            last_time = 0
            for action in self.actions:
                if not self.playing: break
                
                # Apply speed to the wait time
                wait_time = (action['time'] - last_time) / speed
                time.sleep(max(0, wait_time))
                last_time = action['time']

                try:
                    if action['type'] == 'move':
                        m_controller.position = (action['x'], action['y'])
                    elif action['type'] == 'click':
                        m_controller.position = (action['x'], action['y'])
                        button = getattr(mouse.Button, action['button'].split('.')[-1])
                        if action['pressed']: m_controller.press(button)
                        else: m_controller.release(button)
                    elif action['type'] == 'scroll':
                        m_controller.position = (action['x'], action['y'])
                        m_controller.scroll(action['dx'], action['dy'])
                    elif action['type'] == 'key_press':
                        key = self.parse_key(action['key'])
                        if key: k_controller.press(key)
                    elif action['type'] == 'key_release':
                        key = self.parse_key(action['key'])
                        if key: k_controller.release(key)
                except Exception:
                    pass

            if loops > 0 and current_loop >= loops:
                break
            if not self.playing:
                break

        self.playing = False
        self.root.after(0, lambda: self.status_var.set("狀態：播放完成"))
        self.root.after(0, lambda: self.play_btn.config(text="開始播放 (F10)", bg="#2ecc71"))

    def parse_key(self, key_data):
        if isinstance(key_data, dict):
            if 'vk' in key_data:
                return keyboard.KeyCode.from_vk(key_data['vk'])
            if 'char' in key_data:
                return key_data['char']
            key_str = key_data.get('str', '')
        else:
            key_str = key_data

        if key_str.startswith('Key.'):
            name = key_str.split('.')[-1]
            return getattr(keyboard.Key, name, None)
        return key_str

    def save_actions(self):
        if not self.actions:
            messagebox.showwarning("警告", "沒有動作可儲存！")
            return
        file_path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(self.actions, f)
            messagebox.showinfo("成功", "錄影已儲存完成！")

    def load_actions(self):
        file_path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if file_path:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.actions = json.load(f)
            self.action_count.set(len(self.actions))
            messagebox.showinfo("成功", f"成功讀取 {len(self.actions)} 個動作！")

    def create_tray_icon(self):
        def on_open(icon, item):
            self.root.after(0, self.show_window)

        def on_exit(icon, item):
            icon.stop()
            self.root.after(0, self.root.destroy)

        # Create a simple icon image
        image = Image.new('RGB', (64, 64), color=(46, 204, 113))
        d = ImageDraw.Draw(image)
        d.rectangle([16, 16, 48, 48], fill=(255, 255, 255))
        
        menu = pystray.Menu(
            pystray.MenuItem("開啟程式", on_open),
            pystray.MenuItem("結束程式", on_exit)
        )
        self.tray_icon = pystray.Icon("mouse_recorder", image, "滑鼠錄製器 Pro", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def withdraw_window(self):
        self.root.withdraw()

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

if __name__ == "__main__":
    root = tk.Tk()
    app = MouseActionRecorder(root)
    root.mainloop()
