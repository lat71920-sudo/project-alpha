import csv
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.csv_io import load_requests_csv, load_segments_csv, save_results_csv
from src.segmentation_core import analyze_memory_map, translate_batch


class MemorySimGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("OS_MEM_12 • Memory Segmentation Simulator (Dark Pro)")
        self.root.geometry("1220x810")
        self.root.configure(bg="#0b1120")

        self.seg_path = tk.StringVar(value="input/segments_normal.csv")
        self.req_path = tk.StringVar(value="input/requests_normal.csv")
        self.ram_size = tk.StringVar(value="8192")
        self.ram_size.trace_add("write", self._on_ram_change)

        # Biến cho Test nhanh
        self.test_seg_id = tk.StringVar(value="0")
        self.test_offset = tk.StringVar(value="100")
        self.test_op = tk.StringVar(value="R")
        self.test_counter = 0

        self.table = None
        self.results = []
        # blocks: list of dicts {seg_id, name, start, end, color, perms, present}
        self.blocks = []
        self.total_count = 0
        self.ok_count = 0
        self.fault_count = 0

        # Animation state
        self.anim_job = None
        self.pointer_job = None
        self.pulse_job = None
        self.current_px = None
        self.pointer_label = ""
        self.pointer_is_ok = True
        self.pulse_step = 0
        self.block_progress = 1.0

        self._setup_style()
        self._build_ui()

    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "Dark.TLabelframe",
            background="#111827",
            bordercolor="#1e293b",
            borderwidth=1,
            relief="solid",
        )
        style.configure(
            "Dark.TLabelframe.Label",
            background="#0b1120",
            foreground="#38bdf8",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "Dark.TLabel",
            background="#111827",
            foreground="#cbd5e1",
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview",
            font=("Segoe UI", 9),
            rowheight=27,
            background="#0f172a",
            fieldbackground="#0f172a",
            foreground="#e2e8f0",
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold"),
            background="#1e293b",
            foreground="#38bdf8",
            padding=5,
        )
        style.map("Treeview.Heading", background=[("active", "#334155")])
        style.map("Treeview", background=[("selected", "#2563eb")])

    def _build_ui(self):
        # 1. Header Bar
        header = tk.Frame(
            self.root,
            bg="#0f172a",
            height=56,
            highlightthickness=1,
            highlightbackground="#1e293b",
        )
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header,
            text="⚡ OS_MEM_12  |  MÔ PHỎNG PHÂN ĐOẠN BỘ NHỚ",
            bg="#0f172a",
            fg="#f8fafc",
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left", padx=20)
        tk.Label(
            header,
            text="● REAL-TIME RAM SYNC  •  HEX/BYTE MONITOR",
            bg="#0f172a",
            fg="#10b981",
            font=("Consolas", 9, "bold"),
        ).pack(side="right", padx=20)

        # 2. Input Configuration
        cfg = ttk.LabelFrame(
            self.root, text=" 1. Cấu hình đầu vào ", style="Dark.TLabelframe", padding=10
        )
        cfg.pack(fill="x", padx=14, pady=(10, 4))

        ttk.Label(cfg, text="Segments CSV:", style="Dark.TLabel").grid(
            row=0, column=0, sticky="w", pady=3
        )
        tk.Entry(
            cfg,
            textvariable=self.seg_path,
            width=42,
            bg="#1e293b",
            fg="#f8fafc",
            insertbackground="#38bdf8",
            relief="flat",
            font=("Consolas", 9),
        ).grid(row=0, column=1, padx=8, pady=3, ipady=4)
        tk.Button(
            cfg,
            text="Chọn...",
            command=lambda: self._browse(self.seg_path),
            bg="#334155",
            fg="#f8fafc",
            relief="flat",
            padx=12,
            cursor="hand2",
        ).grid(row=0, column=2, padx=4)

        ttk.Label(cfg, text="Requests CSV:", style="Dark.TLabel").grid(
            row=1, column=0, sticky="w", pady=3
        )
        tk.Entry(
            cfg,
            textvariable=self.req_path,
            width=42,
            bg="#1e293b",
            fg="#f8fafc",
            insertbackground="#38bdf8",
            relief="flat",
            font=("Consolas", 9),
        ).grid(row=1, column=1, padx=8, pady=3, ipady=4)
        tk.Button(
            cfg,
            text="Chọn...",
            command=lambda: self._browse(self.req_path),
            bg="#334155",
            fg="#f8fafc",
            relief="flat",
            padx=12,
            cursor="hand2",
        ).grid(row=1, column=2, padx=4)

        ttk.Label(cfg, text="RAM Size (B):", style="Dark.TLabel").grid(
            row=0, column=3, padx=(18, 4)
        )
        tk.Entry(
            cfg,
            textvariable=self.ram_size,
            width=10,
            bg="#1e293b",
            fg="#38bdf8",
            insertbackground="#38bdf8",
            relief="flat",
            font=("Consolas", 10, "bold"),
        ).grid(row=0, column=4, padx=4, ipady=3)
        tk.Label(
            cfg,
            text="(Tự cập nhật khi gõ)",
            bg="#111827",
            fg="#64748b",
            font=("Segoe UI", 8),
        ).grid(row=1, column=3, columnspan=2)

        tk.Button(
            cfg,
            text="▶ Chạy mô phỏng",
            command=self.run_sim,
            bg="#2563eb",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=20,
            pady=5,
            cursor="hand2",
        ).grid(row=0, column=5, padx=(20, 6))

        tk.Button(
            cfg,
            text="💾 Xuất CSV",
            command=self.export_csv,
            bg="#059669",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=20,
            pady=5,
            cursor="hand2",
        ).grid(row=1, column=5, padx=(20, 6), pady=3)

        # 3. Quick Fault Tester
        test_bar = ttk.LabelFrame(
            self.root,
            text=" 2. Kiểm tra nhanh 1 yêu cầu (Kiểm tra quyền R/W/X, giới hạn & tự đếm KPI) ",
            style="Dark.TLabelframe",
            padding=8,
        )
        test_bar.pack(fill="x", padx=14, pady=4)

        ttk.Label(test_bar, text="Segment ID:", style="Dark.TLabel").pack(
            side="left", padx=(4, 4)
        )
        tk.Entry(
            test_bar,
            textvariable=self.test_seg_id,
            width=7,
            bg="#1e293b",
            fg="#f8fafc",
            insertbackground="#38bdf8",
            relief="flat",
            font=("Consolas", 10),
        ).pack(side="left", ipady=3)

        ttk.Label(test_bar, text="Offset (B):", style="Dark.TLabel").pack(
            side="left", padx=(14, 4)
        )
        tk.Entry(
            test_bar,
            textvariable=self.test_offset,
            width=11,
            bg="#1e293b",
            fg="#f8fafc",
            insertbackground="#38bdf8",
            relief="flat",
            font=("Consolas", 10),
        ).pack(side="left", ipady=3)

        ttk.Label(test_bar, text="Quyền:", style="Dark.TLabel").pack(
            side="left", padx=(14, 4)
        )
        ttk.Combobox(
            test_bar,
            textvariable=self.test_op,
            values=["R", "W", "X"],
            width=4,
            state="readonly",
        ).pack(side="left")

        tk.Button(
            test_bar,
            text="⚡ Kiểm tra ngay",
            command=self.run_quick_test,
            bg="#7c3aed",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=4,
            cursor="hand2",
        ).pack(side="left", padx=14)

        self.quick_result_lbl = tk.Label(
            test_bar,
            text="Bấm 'Chạy mô phỏng' trước, sau đó nhập thử địa chỉ để test.",
            bg="#111827",
            fg="#94a3b8",
            font=("Segoe UI", 9, "bold"),
        )
        self.quick_result_lbl.pack(side="left", padx=8)

        # 4. KPI Dashboard Cards
        kpi_frame = tk.Frame(self.root, bg="#0b1120")
        kpi_frame.pack(fill="x", padx=14, pady=6)
        self.kpi_total = self._make_kpi_card(
            kpi_frame, "TỔNG YÊU CẦU", "0", "#38bdf8", "#0f172a"
        )
        self.kpi_ok = self._make_kpi_card(
            kpi_frame, "THÀNH CÔNG (OK)", "0", "#10b981", "#0f172a"
        )
        self.kpi_fault = self._make_kpi_card(
            kpi_frame, "LỖI (FAULT)", "0", "#f43f5e", "#0f172a"
        )
        self.kpi_ram = self._make_kpi_card(
            kpi_frame, "RAM ĐÃ SỬ DỤNG", "0%", "#a78bfa", "#0f172a"
        )

        # 5. Physical Memory Map
        map_frame = ttk.LabelFrame(
            self.root,
            text=" 3. Bản đồ bộ nhớ vật lý (Physical RAM Map) — Click một dòng bên dưới để định vị PA ",
            style="Dark.TLabelframe",
            padding=8,
        )
        map_frame.pack(fill="x", padx=14, pady=4)
        self.canvas = tk.Canvas(
            map_frame, height=195, bg="#0f172a", highlightthickness=0
        )
        self.canvas.pack(fill="x")

        # 6. Results Table
        tbl_frame = ttk.LabelFrame(
            self.root,
            text=" 4. Kết quả dịch địa chỉ & Nhật ký lỗi ",
            style="Dark.TLabelframe",
            padding=6,
        )
        tbl_frame.pack(fill="both", expand=True, padx=14, pady=(4, 12))

        cols = (
            "request_id",
            "segment_id",
            "offset",
            "status",
            "fault_code",
            "pa",
            "message",
        )
        self.tree = ttk.Treeview(tbl_frame, columns=cols, show="headings")
        widths = {
            "request_id": 90,
            "segment_id": 85,
            "offset": 85,
            "status": 75,
            "fault_code": 155,
            "pa": 80,
            "message": 495,
        }
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(
                c, width=widths[c], anchor="w" if c == "message" else "center"
            )

        self.tree.tag_configure("ok_row", background="#064e3b", foreground="#d1fae5")
        self.tree.tag_configure("err_row", background="#7f1d1d", foreground="#ffe4e6")
        self.tree.bind("<<TreeviewSelect>>", self._on_row_select)

        scroll = ttk.Scrollbar(tbl_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _make_kpi_card(self, parent, title, value, accent, bg):
        card = tk.Frame(
            parent,
            bg=bg,
            highlightthickness=1,
            highlightbackground="#1e293b",
            padx=16,
            pady=8,
        )
        card.pack(side="left", fill="x", expand=True, padx=4)
        tk.Frame(card, bg=accent, height=3).pack(fill="x", side="top", pady=(0, 6))
        tk.Label(
            card, text=title, bg=bg, fg="#94a3b8", font=("Segoe UI", 8, "bold")
        ).pack(anchor="w")
        val_lbl = tk.Label(
            card, text=value, bg=bg, fg=accent, font=("Consolas", 17, "bold")
        )
        val_lbl.pack(anchor="w")
        return val_lbl

    def _update_kpis(self, used_bytes=None, ram=None):
        self.kpi_total.config(text=str(self.total_count))
        self.kpi_ok.config(text=str(self.ok_count))
        self.kpi_fault.config(text=str(self.fault_count))
        if used_bytes is not None and ram and ram > 0:
            pct = (used_bytes / ram) * 100
            if pct > 100:
                self.kpi_ram.config(
                    text=f"{pct:.1f}% (TRÀN!)", fg="#f43f5e"
                )
            else:
                self.kpi_ram.config(
                    text=f"{pct:.1f}% ({used_bytes}B)", fg="#a78bfa"
                )

    def _on_ram_change(self, *_args):
        """Tự động cập nhật bản đồ RAM và KPI ngay khi người dùng gõ đổi RAM Size."""
        if not self.blocks:
            return
        try:
            ram = int(self.ram_size.get().strip())
            if ram <= 0:
                return
        except ValueError:
            return
        used_bytes = sum(max(0, b["end"] - b["start"]) for b in self.blocks)
        self._update_kpis(used_bytes, ram)
        self.current_px = None
        self.pulse_step = 0
        self._render_memory_map(ram)

    def _browse(self, var):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if path:
            var.set(path)

    def _read_blocks_from_csv(self, csv_path):
        palette = [
            "#e11d48", "#2563eb", "#f59e0b", "#10b981",
            "#06b6d4", "#8b5cf6", "#6366f1", "#ec4899",
        ]
        blocks = []
        with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                try:
                    seg_id = str(row.get("segment_id") or row.get("id") or idx).strip()
                    name = (
                        row.get("name")
                        or row.get("segment_name")
                        or f"SEG_{seg_id}"
                    ).strip()
                    base = int(float(row.get("base") or row.get("base_addr") or 0))
                    limit = int(float(row.get("limit") or row.get("size") or 0))

                    # Đọc quyền (R/W/X) và cờ present nếu có trong CSV
                    perms_raw = str(
                        row.get("permissions")
                        or row.get("perms")
                        or row.get("access")
                        or "RWX"
                    ).upper()
                    present_raw = str(
                        row.get("present")
                        or row.get("in_memory")
                        or "1"
                    ).strip().lower()
                    is_present = present_raw not in ("0", "false", "no", "n", "")

                    if limit > 0:
                        blocks.append(
                            {
                                "seg_id": seg_id,
                                "name": name,
                                "start": base,
                                "end": base + limit,
                                "color": palette[idx % len(palette)],
                                "perms": perms_raw,
                                "present": is_present,
                            }
                        )
                except Exception:
                    continue
        blocks.sort(key=lambda x: x["start"])
        return blocks

    def _ram_x(self, addr, ram_size, x_pad, w):
        return x_pad + (max(0, min(addr, ram_size)) / max(ram_size, 1)) * w

    def _render_memory_map(self, ram_size):
        self.canvas.delete("all")
        self.root.update_idletasks()
        x_pad = 28
        w = max(self.canvas.winfo_width() - 2 * x_pad, 840)
        y0, h = 52, 68

        # Khung thanh RAM vật lý
        self.canvas.create_rectangle(
            x_pad - 2,
            y0 - 2,
            x_pad + w + 2,
            y0 + h + 2,
            fill="#1e293b",
            outline="#334155",
            width=2,
        )

        # Thước đo Byte + Hex
        steps = 8
        for i in range(steps + 1):
            frac = i / steps
            x = x_pad + frac * w
            val = int(ram_size * frac)
            self.canvas.create_line(x, y0 + h + 2, x, y0 + h + 9, fill="#475569")
            anchor = "w" if i == 0 else ("e" if i == steps else "center")
            self.canvas.create_text(
                x,
                y0 + h + 18,
                text=f"{val}B",
                anchor=anchor,
                font=("Consolas", 8, "bold"),
                fill="#94a3b8",
            )
            self.canvas.create_text(
                x,
                y0 + h + 30,
                text=f"0x{val:04X}",
                anchor=anchor,
                font=("Consolas", 7),
                fill="#475569",
            )

        # Vẽ các khối phân đoạn
        p = self.block_progress
        has_overflow = False
        for i, b in enumerate(self.blocks):
            start, end, name, color, seg_id = (
                b["start"],
                b["end"],
                b["name"],
                b["color"],
                b["seg_id"],
            )
            if start >= ram_size:
                has_overflow = True
                continue
            clipped_end = min(end, ram_size)
            if end > ram_size:
                has_overflow = True

            x1 = x_pad + (start / ram_size) * w
            x2 = x_pad + (clipped_end / ram_size) * w
            bw = x2 - x1
            cur_y0 = y0 + (1.0 - p) * (h / 2)
            cur_y1 = y0 + h - (1.0 - p) * (h / 2)

            self.canvas.create_rectangle(
                x1, cur_y0, x2, cur_y1, fill=color, outline="#0f172a", width=2
            )
            if p > 0.5:
                self.canvas.create_rectangle(
                    x1 + 1,
                    cur_y0 + 1,
                    x2 - 1,
                    cur_y0 + 5,
                    fill="#ffffff",
                    stipple="gray25",
                    outline="",
                )

            if p > 0.65 and bw > 30:
                short_name = (
                    name if bw > 88 else (name[:7] + "…" if len(name) > 8 else name)
                )
                font_size = 8 if bw > 60 else 7
                self.canvas.create_text(
                    (x1 + x2) / 2,
                    y0 + h / 2 - 9,
                    text=short_name,
                    fill="#ffffff",
                    font=("Segoe UI", font_size, "bold"),
                )
                self.canvas.create_text(
                    (x1 + x2) / 2,
                    y0 + h / 2 + 8,
                    text=f"{end - start}B",
                    fill="#e2e8f0",
                    font=("Consolas", 7),
                )

            # Chú thích (Legend) kèm quyền
            lx = x_pad + (i % 5) * 222
            ly = y0 + h + 48 + (i // 5) * 19
            self.canvas.create_rectangle(lx, ly, lx + 12, ly + 12, fill=color, outline="")
            self.canvas.create_text(
                lx + 18,
                ly + 6,
                text=f"[{seg_id}] {name} ({start}–{end - 1}) [{b['perms']}]",
                anchor="w",
                font=("Segoe UI", 8),
                fill="#cbd5e1",
            )

        # Cảnh báo đỏ nếu RAM hiện tại quá nhỏ so với phân đoạn
        if has_overflow:
            self.canvas.create_text(
                x_pad + w - 4,
                y0 - 12,
                text=f"⚠ CẢNH BÁO: Có phân đoạn tràn khỏi RAM {ram_size}B!",
                anchor="e",
                font=("Segoe UI", 8, "bold"),
                fill="#f43f5e",
            )

        # Kim định vị + sóng radar
        if self.current_px is not None:
            px = self.current_px
            color_ptr = "#10b981" if self.pointer_is_ok else "#f43f5e"

            if self.pulse_step > 0:
                r = 8 + self.pulse_step * 4
                self.canvas.create_oval(
                    px - r,
                    y0 + h / 2 - r,
                    px + r,
                    y0 + h / 2 + r,
                    outline=color_ptr,
                    width=2,
                )

            self.canvas.create_line(px, y0 - 18, px, y0 + h + 6, fill=color_ptr, width=3)
            self.canvas.create_polygon(
                px - 6, y0 - 12, px + 6, y0 - 12, px, y0 - 2, fill=color_ptr
            )
            badge_x = min(max(px, x_pad + 115), x_pad + w - 115)
            self.canvas.create_rectangle(
                badge_x - 115,
                y0 - 40,
                badge_x + 115,
                y0 - 15,
                fill=color_ptr,
                outline="#ffffff",
                width=1,
            )
            self.canvas.create_text(
                badge_x,
                y0 - 28,
                text=self.pointer_label,
                fill="#ffffff",
                font=("Segoe UI", 8, "bold"),
            )

    def _animate_blocks_ease(self, ram_size, frame=0, total_frames=18):
        t = frame / total_frames
        self.block_progress = 1 - (1 - t) ** 3
        self._render_memory_map(ram_size)
        if frame < total_frames:
            self.anim_job = self.root.after(
                16,
                lambda: self._animate_blocks_ease(ram_size, frame + 1, total_frames),
            )
        else:
            self.block_progress = 1.0
            self.anim_job = None

    def _slide_pointer_to(self, target_pa, label, is_ok, ram_size):
        if self.pointer_job:
            self.root.after_cancel(self.pointer_job)
        if self.pulse_job:
            self.root.after_cancel(self.pulse_job)

        self.pointer_label = label
        self.pointer_is_ok = is_ok

        x_pad = 28
        w = max(self.canvas.winfo_width() - 2 * x_pad, 840)
        target_x = self._ram_x(
            target_pa if target_pa is not None else ram_size / 2, ram_size, x_pad, w
        )

        if self.current_px is None:
            self.current_px = target_x

        def step():
            diff = target_x - self.current_px
            if abs(diff) > 1.2:
                self.current_px += diff * 0.28
                self._render_memory_map(ram_size)
                self.pointer_job = self.root.after(16, step)
            else:
                self.current_px = target_x
                self.pointer_job = None
                self._start_pulse(ram_size, 0)

        step()

    def _start_pulse(self, ram_size, step_idx):
        self.pulse_step = step_idx
        self._render_memory_map(ram_size)
        if step_idx < 8:
            self.pulse_job = self.root.after(
                40, lambda: self._start_pulse(ram_size, step_idx + 1)
            )
        else:
            self.pulse_step = 0
            self._render_memory_map(ram_size)
            self.pulse_job = None

    def _on_row_select(self, _event):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        if not vals:
            return
        req_id, _seg, _off, status, fault_code, pa_str, _msg = vals
        try:
            ram = int(self.ram_size.get().strip())
        except Exception:
            ram = 8192

        if str(status).upper() == "OK" and str(pa_str).strip() != "":
            pa = int(pa_str)
            self._slide_pointer_to(pa, f"✓ {req_id} • PA={pa} (0x{pa:X})", True, ram)
        else:
            self._slide_pointer_to(None, f"✗ {req_id} • {fault_code}", False, ram)

    def run_quick_test(self):
        if not self.blocks:
            messagebox.showwarning(
                "Chưa có dữ liệu", "Hãy bấm 'Chạy mô phỏng' trước để nạp bảng phân đoạn!"
            )
            return

        self.test_counter += 1
        req_id = f"TEST_{self.test_counter}"
        seg_id = self.test_seg_id.get().strip()
        op = self.test_op.get().strip().upper()
        offset_raw = self.test_offset.get().strip()

        try:
            offset = int(offset_raw)
            ram = int(self.ram_size.get().strip())
        except ValueError:
            self.quick_result_lbl.config(
                text="✗ LỖI: Offset và RAM Size phải là số nguyên!", fg="#f43f5e"
            )
            return

        found = next((b for b in self.blocks if str(b["seg_id"]) == seg_id), None)

        if not found:
            fault_code = "SEGMENT_NOT_FOUND"
            msg = f"Không tồn tại Segment ID = {seg_id}."
            is_ok, pa, ptr_pa = False, "", None
        else:
            name, start, end = found["name"], found["start"], found["end"]
            limit = end - start
            if not found["present"]:
                fault_code = "SEGMENT_NOT_PRESENT"
                msg = f"Phân đoạn {name} hiện chưa có trong RAM (Swapped out)!"
                is_ok, pa, ptr_pa = False, "", start
            elif op not in found["perms"]:
                fault_code = "PERMISSION_DENIED"
                msg = f"Từ chối quyền '{op}' trên {name} (Chỉ cho phép: {found['perms']})!"
                is_ok, pa, ptr_pa = False, "", start
            elif offset < 0 or offset >= limit:
                fault_code = "OUT_OF_BOUNDS"
                msg = f"Offset {offset} vượt giới hạn của {name} [0..{limit - 1}]!"
                is_ok, pa, ptr_pa = False, "", min(end - 1, ram)
            elif start + offset >= ram:
                fault_code = "RAM_OVERFLOW"
                msg = f"PA={start + offset} vượt dung lượng RAM ({ram}B)!"
                is_ok, pa, ptr_pa = False, "", ram
            else:
                fault_code = "FaultCode.OK"
                pa = start + offset
                ptr_pa = pa
                msg = f"Dịch thành công: <{seg_id}, {offset}> ({op}) -> PA={pa} (0x{pa:X}) trong {name}."
                is_ok = True

        item_id = self.tree.insert(
            "",
            0,
            values=(
                req_id,
                seg_id,
                offset,
                "OK" if is_ok else "FAULT",
                fault_code,
                pa,
                msg,
            ),
            tags=("ok_row" if is_ok else "err_row",),
        )
        self.tree.selection_set(item_id)
        self.tree.see(item_id)

        self.total_count += 1
        if is_ok:
            self.ok_count += 1
            self.quick_result_lbl.config(text=f"✓ ĐÚNG: {msg}", fg="#10b981")
            self._slide_pointer_to(ptr_pa, f"✓ {req_id} • PA={pa}", True, ram)
        else:
            self.fault_count += 1
            self.quick_result_lbl.config(
                text=f"✗ LỖI ({fault_code}): {msg}", fg="#f43f5e"
            )
            self._slide_pointer_to(ptr_pa, f"✗ {req_id} • {fault_code}", False, ram)

        used_bytes = sum(max(0, b["end"] - b["start"]) for b in self.blocks)
        self._update_kpis(used_bytes, ram)

    def run_sim(self):
        try:
            if self.anim_job:
                self.root.after_cancel(self.anim_job)
                self.anim_job = None

            ram = int(self.ram_size.get().strip())
            if ram <= 0:
                raise ValueError("RAM Size phải lớn hơn 0.")

            seg_file = self.seg_path.get().strip()
            req_file = self.req_path.get().strip()

            self.table = load_segments_csv(seg_file)
            requests = load_requests_csv(req_file)
            _ = analyze_memory_map(self.table)
            self.results = translate_batch(self.table, requests)

            self.blocks = self._read_blocks_from_csv(seg_file)
            self.current_px = None
            self.pulse_step = 0

            used_bytes = sum(max(0, b["end"] - b["start"]) for b in self.blocks)

            for row in self.tree.get_children():
                self.tree.delete(row)

            self.ok_count = 0
            for r in self.results:
                req = getattr(r, "request", None)
                req_id = getattr(req, "request_id", getattr(r, "request_id", ""))
                seg_id = getattr(req, "segment_id", getattr(r, "segment_id", ""))
                offset = getattr(req, "offset", getattr(r, "offset", ""))
                status = getattr(r, "status", "")
                fault = getattr(r, "fault_code", "")
                pa = getattr(r, "physical_address", "")
                msg = getattr(r, "message", "")
                is_ok = str(status).upper() == "OK"
                if is_ok:
                    self.ok_count += 1
                self.tree.insert(
                    "",
                    "end",
                    values=(
                        req_id,
                        seg_id,
                        offset,
                        status,
                        fault,
                        pa if pa is not None else "",
                        msg,
                    ),
                    tags=("ok_row" if is_ok else "err_row",),
                )

            self.total_count = len(self.results)
            self.fault_count = self.total_count - self.ok_count
            self._update_kpis(used_bytes, ram)

            self.quick_result_lbl.config(
                text="Sẵn sàng! Thử đổi RAM Size hoặc nhập Segment ID & Offset để test.",
                fg="#94a3b8",
            )

            self.block_progress = 0.0
            self._animate_blocks_ease(ram, 0, 18)

        except Exception as e:
            messagebox.showerror("Lỗi chạy mô phỏng", str(e))

    def export_csv(self):
        if not self.results:
            messagebox.showwarning(
                "Chưa có dữ liệu", "Hãy chạy mô phỏng trước khi xuất CSV."
            )
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")]
        )
        if path:
            try:
                save_results_csv(self.results, path)
                messagebox.showinfo("Thành công", f"Đã xuất kết quả ra:\n{path}")
            except Exception as e:
                messagebox.showerror("Lỗi xuất CSV", str(e))


if __name__ == "__main__":
    root = tk.Tk()
    app = MemorySimGUI(root)
    root.mainloop()