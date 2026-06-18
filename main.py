"""
main.py
--------
Entry point for the QR Code Generator desktop application.

Built with:
    - Tkinter / ttk  -> GUI
    - Pillow         -> image handling & preview rendering
    - qrcode         -> QR code generation
    - SQLite3        -> generation history storage
    - OpenCV         -> scanning/verifying generated QR codes

Run with:  python main.py
"""

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from PIL import Image, ImageTk

from qr_generator import QRCodeGenerator
from database import QRDatabase
from bulk_generator import generate_from_csv
from qr_scanner import scan_qr_code


# --------------------------------------------------------------------
# App-wide constants (centralised so the look & feel is easy to tweak)
# --------------------------------------------------------------------
APP_TITLE = "QR Code Generator"
OUTPUT_DIR = "generated_qrcodes"
DB_PATH = "qr_history.db"

BG_COLOR = "#eef2ff"
HEADER_BG = "#1d4ed8"
PANEL_BG = "#ffffff"
ACCENT_COLOR = "#2563eb"
SUCCESS_COLOR = "#16a34a"
TEXT_COLOR = "#111827"
SUBTLE_TEXT = "#475569"
BORDER_COLOR = "#d1d5db"
FONT_TITLE = ("Segoe UI", 18, "bold")
FONT_SUBTITLE = ("Segoe UI", 11)
FONT_LABEL = ("Segoe UI", 10)
FONT_BUTTON = ("Segoe UI", 10, "bold")


class QRApp(tk.Tk):
    """Main application window for the QR Code Generator."""

    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1020x680")
        self.configure(bg=BG_COLOR)
        self.minsize(940, 620)

        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.style.configure("Accent.TButton", background=ACCENT_COLOR,
                             foreground="white", font=FONT_BUTTON,
                             padding=(10, 8), borderwidth=0)
        self.style.map("Accent.TButton", background=[("active", "#1d4ed8")])
        self.style.configure("Secondary.TButton", background="#334155",
                             foreground="white", font=FONT_BUTTON,
                             padding=(10, 8), borderwidth=0)
        self.style.map("Secondary.TButton", background=[("active", "#475569")])
        self.style.configure("TLabelFrame", background=PANEL_BG, foreground=TEXT_COLOR)
        self.style.configure("TLabel", background=BG_COLOR, foreground=TEXT_COLOR)
        self.style.configure("Treeview", background="white", fieldbackground="white",
                             bordercolor=BORDER_COLOR, foreground=TEXT_COLOR)
        self.style.configure("TEntry", padding=4)
        self.style.configure("TCombobox", padding=4)

        # Core objects shared across the app
        self.generator = QRCodeGenerator()
        self.db = QRDatabase(db_path=DB_PATH)

        # Mutable state tracked while the user interacts with the form
        self.fill_color = "#000000"
        self.logo_path = None
        self.current_image = None       # PIL image currently shown in preview
        self.current_payload = None     # raw string encoded in current_image
        self.current_qr_type = None

        os.makedirs(OUTPUT_DIR, exist_ok=True)

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self):
        self._build_header()
        self._build_intro_banner()

        body = tk.Frame(self, bg=BG_COLOR)
        body.pack(fill="both", expand=True, padx=20, pady=10)

        self._build_input_panel(body)
        self._build_preview_panel(body)
        self._build_status_bar()

    def _build_header(self):
        # No fixed height / pack_propagate(False) here — the frame is left
        # free to size itself to its content, so nothing ever gets clipped.
        header = tk.Frame(self, bg=HEADER_BG)
        header.pack(fill="x")

        row = tk.Frame(header, bg=HEADER_BG)
        row.pack(fill="x", padx=24, pady=18)

        title_frame = tk.Frame(row, bg=HEADER_BG)
        title_frame.pack(side="left")
        tk.Label(title_frame, text="\U0001F517  QR Code Generator", font=FONT_TITLE,
                 bg=HEADER_BG, fg="white").pack(anchor="w")

        btn_frame = tk.Frame(row, bg=HEADER_BG)
        btn_frame.pack(side="right")

        ttk.Button(btn_frame, text="Bulk Generate (CSV)", style="Accent.TButton",
                   command=self.bulk_generate).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="History", style="Accent.TButton",
                   command=self.show_history).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Scan QR", style="Accent.TButton",
                   command=self.scan_existing_qr).pack(side="left", padx=4)

        tk.Frame(header, bg="#93c5fd", height=3).pack(fill="x", side="bottom")

    def _build_intro_banner(self):
        banner = tk.Frame(self, bg="#eff6ff")
        banner.pack(fill="x")

        inner = tk.Frame(banner, bg="#eff6ff")
        inner.pack(fill="x", padx=24, pady=14)

        icon = tk.Label(inner, text="\u2728", font=("Segoe UI", 13),
                         bg="#eff6ff", fg=ACCENT_COLOR)
        icon.pack(side="left", anchor="n", padx=(0, 10))

        self.intro_label = tk.Label(
            inner,
            text="Create clean, scan-ready QR codes.",
            font=FONT_SUBTITLE, bg="#eff6ff", fg=SUBTLE_TEXT,
            justify="left", anchor="w"
        )
        self.intro_label.pack(side="left", fill="x", expand=True)

        # Re-wrap the description to match the current window width instead
        # of a hardcoded pixel value, so it can never overflow off-screen.
        def _update_wrap(event):
            new_width = event.width - 24 * 2 - 30  # subtract padding + icon
            if new_width > 100:
                self.intro_label.configure(wraplength=new_width)

        banner.bind("<Configure>", _update_wrap)

    def _build_input_panel(self, parent):
        panel = tk.LabelFrame(parent, text="QR Code Details", font=FONT_LABEL,
                               bg="white", padx=15, pady=15)
        panel.pack(side="left", fill="y", padx=(0, 15))

        # --- QR type selector ---
        tk.Label(panel, text="QR Type:", font=FONT_LABEL, bg="white").grid(
            row=0, column=0, sticky="w", pady=5)
        self.qr_type_var = tk.StringVar(value="text")
        type_dropdown = ttk.Combobox(
            panel, textvariable=self.qr_type_var, state="readonly",
            values=["text", "url", "phone", "email", "wifi"], width=22
        )
        type_dropdown.grid(row=0, column=1, pady=5, sticky="w")
        type_dropdown.bind("<<ComboboxSelected>>", lambda e: self._refresh_fields())

        # --- Dynamic input fields (change based on the selected QR type) ---
        self.fields_frame = tk.Frame(panel, bg="white")
        self.fields_frame.grid(row=1, column=0, columnspan=2, sticky="w", pady=10)
        self.field_vars = {}
        self._refresh_fields()

        # --- Color picker ---
        tk.Label(panel, text="QR Color:", font=FONT_LABEL, bg="white").grid(
            row=2, column=0, sticky="w", pady=(15, 5))
        color_frame = tk.Frame(panel, bg="white")
        color_frame.grid(row=2, column=1, sticky="w", pady=(15, 5))
        self.color_preview = tk.Label(color_frame, text="    ", bg=self.fill_color,
                                       relief="solid", borderwidth=1)
        self.color_preview.pack(side="left", padx=(0, 8))
        ttk.Button(color_frame, text="Choose Color",
                   command=self.choose_color).pack(side="left")

        # --- Logo picker ---
        tk.Label(panel, text="Logo (optional):", font=FONT_LABEL, bg="white").grid(
            row=3, column=0, sticky="w", pady=(15, 5))
        logo_frame = tk.Frame(panel, bg="white")
        logo_frame.grid(row=3, column=1, sticky="w", pady=(15, 5))
        self.logo_label = tk.Label(logo_frame, text="No logo selected",
                                    font=FONT_LABEL, bg="white")
        self.logo_label.pack(side="left", padx=(0, 8))
        ttk.Button(logo_frame, text="Browse...",
                   command=self.choose_logo).pack(side="left", padx=(0, 5))
        ttk.Button(logo_frame, text="Remove",
                   command=self.remove_logo).pack(side="left")

        # --- Action buttons ---
        action_frame = tk.Frame(panel, bg="white")
        action_frame.grid(row=4, column=0, columnspan=2, pady=(25, 5))

        self.generate_btn = ttk.Button(
            action_frame, text="Generate QR Code", style="Accent.TButton",
            command=self.generate_qr
        )
        self.generate_btn.pack(side="left", padx=5)

        self.save_btn = ttk.Button(
            action_frame, text="Save as PNG", style="Secondary.TButton",
            command=self.save_qr, state="disabled"
        )
        self.save_btn.pack(side="left", padx=5)

    def _build_preview_panel(self, parent):
        panel = tk.LabelFrame(parent, text="Preview", font=FONT_LABEL,
                               bg="white", padx=15, pady=15)
        panel.pack(side="left", fill="both", expand=True)

        self.preview_canvas = tk.Label(panel, bg="white", text="QR preview will appear here",
                                        font=FONT_LABEL, fg="#888")
        self.preview_canvas.pack(expand=True)

    def _build_status_bar(self):
        self.status_var = tk.StringVar(value="Ready.")
        status_bar = tk.Label(self, textvariable=self.status_var, anchor="w",
                               bg="#e5e7eb", font=FONT_LABEL, padx=10, pady=4)
        status_bar.pack(fill="x", side="bottom")

    # ------------------------------------------------------------------
    # Dynamic field rendering — the form reshapes itself per QR type
    # ------------------------------------------------------------------
    def _refresh_fields(self):
        for widget in self.fields_frame.winfo_children():
            widget.destroy()
        self.field_vars = {}

        qr_type = self.qr_type_var.get()

        def add_field(label_text, key, row, width=28, show=None):
            tk.Label(self.fields_frame, text=label_text, font=FONT_LABEL, bg="white").grid(
                row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar()
            tk.Entry(self.fields_frame, textvariable=var, width=width, show=show).grid(
                row=row, column=1, pady=3, padx=(5, 0))
            self.field_vars[key] = var

        if qr_type == "text":
            add_field("Text:", "text", 0)
        elif qr_type == "url":
            add_field("URL:", "url", 0)
        elif qr_type == "phone":
            add_field("Phone Number:", "phone", 0)
        elif qr_type == "email":
            add_field("Email Address:", "email", 0)
            add_field("Subject:", "subject", 1)
            add_field("Body:", "body", 2)
        elif qr_type == "wifi":
            add_field("Wi-Fi SSID:", "ssid", 0)
            add_field("Password:", "password", 1, show="*")
            tk.Label(self.fields_frame, text="Encryption:", font=FONT_LABEL, bg="white").grid(
                row=2, column=0, sticky="w", pady=3)
            enc_var = tk.StringVar(value="WPA")
            ttk.Combobox(self.fields_frame, textvariable=enc_var, state="readonly",
                         values=["WPA", "WEP", "nopass"], width=25).grid(row=2, column=1, pady=3)
            self.field_vars["encryption"] = enc_var

    # ------------------------------------------------------------------
    # Color & logo selection
    # ------------------------------------------------------------------
    def choose_color(self):
        color_code = colorchooser.askcolor(title="Choose QR Color")
        if color_code and color_code[1]:
            self.fill_color = color_code[1]
            self.color_preview.configure(bg=self.fill_color)

    def choose_logo(self):
        path = filedialog.askopenfilename(
            title="Select Logo Image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg")]
        )
        if path:
            self.logo_path = path
            self.logo_label.configure(text=os.path.basename(path))

    def remove_logo(self):
        self.logo_path = None
        self.logo_label.configure(text="No logo selected")

    # ------------------------------------------------------------------
    # Core actions
    # ------------------------------------------------------------------
    def generate_qr(self):
        """Build the payload from input fields and render the QR preview."""
        qr_type = self.qr_type_var.get()
        data = {key: var.get() for key, var in self.field_vars.items()}

        try:
            payload = self.generator.build_payload(qr_type, data)
            if not payload.strip():
                raise ValueError("Please fill in the required field(s) before generating.")

            img = self.generator.generate(
                payload, fill_color=self.fill_color, logo_path=self.logo_path
            )

            self.current_image = img
            self.current_payload = payload
            self.current_qr_type = qr_type

            self._show_preview(img)
            self.save_btn.configure(state="normal")
            self._set_status(f"QR code generated successfully ({qr_type}).")

        except Exception as e:
            messagebox.showerror("Generation Error", str(e))
            self._set_status(f"Error: {e}")

    def _show_preview(self, img: Image.Image):
        """Render the PIL image inside the Tkinter preview label."""
        display_img = img.copy()
        display_img.thumbnail((320, 320))  # keep the preview a reasonable size
        tk_img = ImageTk.PhotoImage(display_img)
        self.preview_canvas.configure(image=tk_img, text="")
        self.preview_canvas.image = tk_img  # keep a reference to avoid garbage collection

    def save_qr(self):
        """Save the currently generated QR code as PNG and log it to history."""
        if self.current_image is None:
            messagebox.showwarning("Nothing to Save", "Please generate a QR code first.")
            return

        default_name = f"qrcode_{self.current_qr_type}.png"
        file_path = filedialog.asksaveasfilename(
            initialdir=OUTPUT_DIR, initialfile=default_name,
            defaultextension=".png", filetypes=[("PNG image", "*.png")]
        )
        if not file_path:
            return

        try:
            self.generator.save(self.current_image, file_path)
            self.db.add_record(self.current_qr_type, self.current_payload,
                                self.fill_color, file_path)
            self._set_status(f"Saved to {file_path}")
            messagebox.showinfo("Saved", f"QR code saved successfully:\n{file_path}")
        except Exception as e:
            messagebox.showerror("Save Error", str(e))
            self._set_status(f"Error saving file: {e}")

    # ------------------------------------------------------------------
    # Advanced features
    # ------------------------------------------------------------------
    def bulk_generate(self):
        """Pick a CSV file and generate QR codes for every row in it."""
        csv_path = filedialog.askopenfilename(
            title="Select CSV File", filetypes=[("CSV files", "*.csv")]
        )
        if not csv_path:
            return

        try:
            success, errors = generate_from_csv(
                csv_path, output_dir=OUTPUT_DIR, fill_color=self.fill_color, db=self.db
            )
            msg = f"Bulk generation complete.\nSuccess: {success}\nErrors: {len(errors)}"
            if errors:
                msg += "\n\nFirst few errors:\n" + "\n".join(
                    f"Row {row}: {err}" for row, err in errors[:5]
                )
            messagebox.showinfo("Bulk Generation Result", msg)
            self._set_status(f"Bulk generated {success} QR codes.")
        except Exception as e:
            messagebox.showerror("Bulk Generation Error", str(e))

    def show_history(self):
        """Open a window listing every QR code generated so far."""
        records = self.db.fetch_all()

        win = tk.Toplevel(self)
        win.title("QR Code History")
        win.geometry("780x420")

        columns = ("ID", "Type", "Content", "Color", "File Path", "Created At")
        tree = ttk.Treeview(win, columns=columns, show="headings")
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=120, anchor="w")
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        for row in records:
            tree.insert("", "end", values=row)

        ttk.Button(win, text="Export History to CSV",
                   command=self.export_history).pack(pady=8)

    def export_history(self):
        """Export the full history table to a CSV file chosen by the user."""
        csv_path = filedialog.asksaveasfilename(
            initialfile="qr_history_export.csv", defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if not csv_path:
            return
        count = self.db.export_to_csv(csv_path)
        messagebox.showinfo("Export Complete", f"Exported {count} records to:\n{csv_path}")

    def scan_existing_qr(self):
        """Let the user pick an existing QR image and decode/verify it."""
        img_path = filedialog.askopenfilename(
            title="Select QR Code Image", filetypes=[("Image files", "*.png *.jpg *.jpeg")]
        )
        if not img_path:
            return
        try:
            decoded = scan_qr_code(img_path)
            if decoded:
                messagebox.showinfo("Scan Result", f"Decoded content:\n\n{decoded}")
            else:
                messagebox.showwarning("Scan Result",
                                        "No QR code could be detected in this image.")
        except Exception as e:
            messagebox.showerror("Scan Error", str(e))

    # ------------------------------------------------------------------
    # Status bar helper
    # ------------------------------------------------------------------
    def _set_status(self, message: str):
        self.status_var.set(message)


if __name__ == "__main__":
    app = QRApp()
    app.mainloop()