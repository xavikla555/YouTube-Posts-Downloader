import os
import re
import json
import requests
import threading
import tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox

# ==========================================
# TUTAJ ZMIENIASZ DOMYŚLNY FOLDER ZAPISU:
# ==========================================
DOMYSLNY_FOLDER_ZAPISU = r"XD"

# --- PALETA KOLORÓW (CIEMNY MOTYW + CIEMNY FIOLET) ---
BG_COLOR = "#121214"         # Bardzo ciemny grafitowy/czarny
SURFACE_COLOR = "#1E1E24"    # Nieco jaśniejsze tło dla pół tekstowych
ACCENT_COLOR = "#6B21A8"     # Ciemny, elegancki fiolet (Purple 800)
ACCENT_HOVER = "#581C87"     # Jeszcze ciemniejszy fiolet po najechaniu (Purple 900)
TEXT_COLOR = "#E2E8F0"       # Jasnoszary tekst (przyjemniejszy niż czysta biel)
TEXT_DIM = "#94A3B8"         # Wyciszony tekst (dla ścieżki folderu)
OUTLINE_COLOR = "#334155"    # Obramowania ramek tekstowych

class YTPostDownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("YouTube Post Downloader")
        self.root.geometry("650x550")
        self.root.configure(bg=BG_COLOR)
        
        # --- STYLIZACJA CZCIONEK ---
        font_main = ("Segoe UI", 10)
        font_title = ("Segoe UI", 11, "bold")
        
        # --- UI ---
        tk.Label(root, text="🔗 Wklej linki do postów (jeden pod drugim):", 
                 bg=BG_COLOR, fg=TEXT_COLOR, font=font_title).pack(anchor="w", padx=15, pady=(15, 5))
        
        # Pole tekstowe na linki
        self.urls_text = scrolledtext.ScrolledText(root, height=7, width=70, bg=SURFACE_COLOR, fg=TEXT_COLOR, 
                                                   insertbackground=TEXT_COLOR, relief="flat", font=font_main,
                                                   highlightthickness=1, highlightbackground=OUTLINE_COLOR, 
                                                   highlightcolor=ACCENT_COLOR, padx=8, pady=8)
        self.urls_text.pack(padx=15, pady=5, fill="x")
        
        # Sekcja folderu
        frame_dir = tk.Frame(root, bg=BG_COLOR)
        frame_dir.pack(fill="x", padx=15, pady=10)
        
        self.save_dir = DOMYSLNY_FOLDER_ZAPISU
        if not os.path.exists(self.save_dir):
            try: os.makedirs(self.save_dir)
            except Exception: self.save_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        
        self.btn_dir = self.create_button(frame_dir, text="📂 Wybierz folder", command=self.choose_directory, is_small=True)
        self.btn_dir.pack(side="left")
        
        self.lbl_dir = tk.Label(frame_dir, text=self.save_dir, bg=BG_COLOR, fg=TEXT_DIM, font=("Segoe UI", 9))
        self.lbl_dir.pack(side="left", padx=10)
        
        # Przycisk pobierania
        self.btn_download = self.create_button(root, text="⬇ POBIERZ OBRAZY", command=self.start_download_thread)
        self.btn_download.pack(pady=15)
        
        tk.Label(root, text="📋 Status:", bg=BG_COLOR, fg=TEXT_COLOR, font=font_title).pack(anchor="w", padx=15)
        
        # Pole logów (wygląd konsoli)
        self.log_text = scrolledtext.ScrolledText(root, height=10, width=70, state='disabled', bg="#0D0D0F", 
                                                  fg=TEXT_COLOR, relief="flat", font=("Consolas", 9),
                                                  highlightthickness=1, highlightbackground=OUTLINE_COLOR,
                                                  padx=8, pady=8)
        self.log_text.pack(padx=15, pady=(5, 15), fill="both", expand=True)
        
        # Kolory statusów w logach
        self.log_text.tag_config("success", foreground="#4ADE80") # Jasny zielony
        self.log_text.tag_config("error", foreground="#F87171")   # Jasny czerwony
        self.log_text.tag_config("info", foreground="#C084FC")    # Fioletowy pastelowy

    def create_button(self, parent, text, command, is_small=False):
        """Tworzy płaski przycisk z efektem zmiany koloru po najechaniu."""
        font = ("Segoe UI", 9, "bold") if is_small else ("Segoe UI", 12, "bold")
        pady = 6 if is_small else 12
        padx = 12 if is_small else 24
        
        btn = tk.Button(parent, text=text, font=font, bg=ACCENT_COLOR, fg="#FFFFFF", 
                        activebackground=ACCENT_HOVER, activeforeground="#FFFFFF",
                        relief="flat", borderwidth=0, cursor="hand2", command=command,
                        padx=padx, pady=pady)
                        
        # Efekt hover (najechanie myszką)
        btn.bind("<Enter>", lambda e: e.widget.config(bg=ACCENT_HOVER))
        btn.bind("<Leave>", lambda e: e.widget.config(bg=ACCENT_COLOR))
        return btn

    def choose_directory(self):
        folder = filedialog.askdirectory(initialdir=self.save_dir)
        if folder:
            self.save_dir = folder
            self.lbl_dir.config(text=self.save_dir)

    def log(self, message):
        self.log_text.config(state='normal')
        
        # Dopasowanie koloru tekstu
        tag = None
        if "[Sukces]" in message: tag = "success"
        elif "[Błąd]" in message: tag = "error"
        elif "[Info]" in message: tag = "info"
        
        self.log_text.insert(tk.END, message + "\n", tag)
        self.log_text.see(tk.END)
        self.log_text.config(state='disabled')

    def extract_image_urls(self, data):
        urls = []
        if isinstance(data, dict):
            if 'backstageImageRenderer' in data:
                try:
                    thumbnails = data['backstageImageRenderer']['image']['thumbnails']
                    best_url = thumbnails[-1]['url']
                    best_url = re.sub(r'=s\d+.*', '=s0', best_url)
                    urls.append(best_url)
                except KeyError:
                    pass
            for key, value in data.items():
                urls.extend(self.extract_image_urls(value))
        elif isinstance(data, list):
            for item in data:
                urls.extend(self.extract_image_urls(item))
        return urls

    def get_yt_initial_data(self, html):
        parts = html.split('<script')
        for part in parts:
            if 'ytInitialData' in part:
                start_idx = part.find('{')
                end_idx = part.rfind('}') + 1
                if start_idx != -1 and end_idx != -1:
                    json_str = part[start_idx:end_idx]
                    try: return json.loads(json_str)
                    except json.JSONDecodeError: continue
        return None

    def download_post(self, url):
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "pl-PL,pl;q=0.9,en-US;q=0.8,en;q=0.7"
        }
        cookies = {"CONSENT": "YES+cb", "SOCS": "CAI"}
        
        self.log(f"Sprawdzam: {url}")
        try:
            response = requests.get(url.strip(), headers=headers, cookies=cookies)
            response.raise_for_status()
            
            if 'consent.youtube.com' in response.url or 'Zanim przejdziesz do YouTube' in response.text:
                self.log("  [Błąd] YouTube wymusza ekran ciasteczek.")
                return

            json_data = self.get_yt_initial_data(response.text)

            if not json_data:
                debug_file = os.path.join(self.save_dir, "debug_html.txt")
                with open(debug_file, "w", encoding="utf-8") as f:
                    f.write(response.text)
                self.log(f"  [Błąd] Nie znaleziono danych. Zapisano kod strony do: debug_html.txt")
                return
                
            image_urls = self.extract_image_urls(json_data)
            image_urls = list(dict.fromkeys(image_urls))
            
            if not image_urls:
                self.log("  [Info] Post nie zawiera obrazów.")
                return
                
            post_id = url.strip().rstrip('/').split('/')[-1]
            
            for i, img_url in enumerate(image_urls, 1):
                try:
                    img_response = requests.get(img_url, headers=headers)
                    img_response.raise_for_status()
                    
                    content_type = img_response.headers.get('Content-Type', '').lower()
                    if 'image/png' in content_type: ext = '.png'
                    elif 'image/webp' in content_type: ext = '.webp'
                    elif 'image/gif' in content_type: ext = '.gif'
                    else: ext = '.jpg'
                    
                    filename = f"{post_id}_{i}{ext}" if len(image_urls) > 1 else f"{post_id}{ext}"
                    filepath = os.path.join(self.save_dir, filename)
                    
                    with open(filepath, 'wb') as handler:
                        handler.write(img_response.content)
                        
                    self.log(f"  [Sukces] Zapisano: {filename}")
                except Exception as img_err:
                    self.log(f"  [Błąd] Nie udało się pobrać obrazu {i}: {str(img_err)}")
                
        except Exception as e:
            self.log(f"  [Błąd] Problem z {url}: {str(e)}")

    def process_downloads(self):
        self.btn_download.config(state="disabled", text="⏳ POBIERANIE...")
        urls = self.urls_text.get("1.0", tk.END).strip().split('\n')
        urls = [u for u in urls if u.strip().startswith("http")]
        
        if not urls:
            self.log("[Błąd] Brak prawidłowych linków do pobrania.")
            self.btn_download.config(state="normal", text="⬇ POBIERZ OBRAZY")
            return
            
        self.log("\nRozpoczynam pobieranie...")
        
        for url in urls:
            self.download_post(url)
            
        self.log("-" * 40 + "\n[Sukces] Zakończono pobieranie wszystkich linków!")
        self.btn_download.config(state="normal", text="⬇ POBIERZ OBRAZY")
        
        # Ukrywanie okienka popup o sukcesie (żeby nie klikać bez sensu), log wystarczy
        # messagebox.showinfo("Gotowe", "Proces pobierania został zakończony.")

    def start_download_thread(self):
        threading.Thread(target=self.process_downloads, daemon=True).start()

if __name__ == "__main__":
    # Ustawienie trybu "aware" poprawia ostrość tekstu i okna na ekranach Windows o wysokiej rozdzielczości (np. laptopy 1080p, monitory 4K)
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root = tk.Tk()
    app = YTPostDownloaderApp(root)
    root.mainloop()