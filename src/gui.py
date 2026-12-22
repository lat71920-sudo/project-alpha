import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from src.csv_io import load_segments_csv, load_requests_csv, save_results_csv
from src.segmentation_core import analyze_memory_map, translate_batch


class MemorySimGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("OS_MEM_12 - Mô phỏng Phân đoạn Bộ nhớ (Desktop GUI)")
        self.root.geometry("1080x680")
        self.results = []

        # 1. Thanh điều khiển
        ctrl = ttk.LabelFrame(root, text="Cấu hình đầu vào", padding=10)
        ctrl.pack(fill="x", padx=10, pady=5)

        self.seg_path = tk.StringVar(value="input/segments_normal.csv")
        self.req_path = tk.StringVar(value="input/requests_normal.csv")
        self.ram_size = tk.StringVar(value="8192")

        ttk.Label(ctrl, text="Segments CSV:").grid(row=0, column=0, sticky="w")
        ttk.Entry(ctrl, textvariable=self.seg_path, width=45).grid(row=0, column=1, padx=5)
        ttk.Button(ctrl, text="Chọn...", command=lambda: self.pick_file(self.seg_path)).grid(row=0, column=2)

        ttk.Label(ctrl, text="Requests CSV:").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(ctrl, textvariable=self.req_path, width=45).grid(row=1, column=1, padx=5)
        ttk.Button(ctrl, text="Chọn...", command=lambda: self.pick_file(self.req_path)).grid(row=1, column=2)

        ttk.Label(ctrl, text="RAM Size (B):").grid(row=0, column=3, padx=(15, 0))
        ttk.Entry(ctrl, textvariable=self.ram_size, width=10).grid(row=0, column=4, padx=5)

        ttk.Button(ctrl, text="Chạy mô phỏng", command=self.run_sim).grid(row=0, column=5, padx=5)
        ttk.Button(ctrl, text="Xuất CSV", command=self.export_csv).grid(row=1, column=5, padx=5)

        # 2. Thông số tổng quan
        self.info_var = tk.StringVar(value="Chưa chạy mô phỏng. Hãy chọn file CSV và nhấn 'Chạy mô phỏng'.")
        ttk.Label(root, textvariable=self.info_var, font=("Segoe UI", 9, "bold"), foreground="#1f4e79").pack(
            anchor="w", padx=12, pady=(2, 0)
        )

        # 3. Bản đồ bộ nhớ (Memory Map)
        map_frame = ttk.LabelFrame(root, text="Bản đồ bộ nhớ vật lý (Memory Map)", padding=10)
        map_frame.pack(fill="x", padx=10, pady=5)
        self.canvas = tk.Canvas(map_frame, height=110, bg="white", highlightthickness=1, highlightbackground="#ccc")
        self.canvas.pack(fill="x")

        # 4. Bảng kết quả dịch địa chỉ (Trace)
        table_frame = ttk.LabelFrame(root, text="Kết quả dịch địa chỉ / Cảnh báo", padding=10)
        table_frame.pack(fill="both", expand=True, padx=10, pady=5)

        cols = ("request_id", "segment_id", "offset", "status", "fault_code", "pa", "message")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings")
        widths = {"request_id": 85, "segment_id": 85, "offset": 70, "status": 65, "fault_code": 165, "pa": 80, "message": 420}
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=widths[c])

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def pick_file(self, var):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if path:
            var.set(path)

    def draw_memory_map(self, analysis, ram_size):
        self.canvas.delete("all")
        self.canvas.update_idletasks()
        w = max(self.canvas.winfo_width(), 900)
        h = 60
        y0 = 20

        colors = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f", "#edc948", "#b07aa1"]
        intervals = getattr(analysis, "intervals", [])

        for i, iv in enumerate(intervals):
            start = getattr(iv, "start", 0)
            end = getattr(iv, "end", 0)
            label = str(getattr(iv, "label", getattr(iv, "name", "")))
            is_free = getattr(iv, "is_free", "FREE" in label.upper())

            x1 = (start / ram_size) * w
            x2 = ((end + 1) / ram_size) * w
            fill = "#e6e6e6" if is_free else colors[i % len(colors)]
            text_color = "#333" if is_free else "white"

            self.canvas.create_rectangle(x1, y0, x2, y0 + h, fill=fill, outline="#555")
            if x2 - x1 > 35:
                self.canvas.create_text((x1 + x2) / 2, y0 + h / 2, text=label, fill=text_color, font=("Segoe UI", 8, "bold"))

    def run_sim(self):
        try:
            ram = int(self.ram_size.get().strip())
            table = load_segments_csv(self.seg_path.get().strip())
            requests = load_requests_csv(self.req_path.get().strip())
            analysis = analyze_memory_map(table)
            self.results = translate_batch(table, requests)

            # Vẽ memory map
            self.draw_memory_map(analysis, ram)

            # Xóa bảng cũ và nạp kết quả mới
            for row in self.tree.get_children():
                self.tree.delete(row)

            ok_count = 0
            for r in self.results:
                req = getattr(r, "request", None)
                req_id = getattr(req, "request_id", getattr(r, "request_id", ""))
                seg_id = getattr(req, "segment_id", getattr(r, "segment_id", ""))
                offset = getattr(req, "offset", getattr(r, "offset", ""))
                status = getattr(r, "status", "")
                fault = getattr(r, "fault_code", "")
                pa = getattr(r, "physical_address", "")
                msg = getattr(r, "message", "")
                if str(status).upper() == "OK":
                    ok_count += 1
                self.tree.insert("", "end", values=(req_id, seg_id, offset, status, fault, pa if pa is not None else "", msg))

            self.info_var.set(f"Hoàn tất: {len(self.results)} yêu cầu | OK: {ok_count} | Fault: {len(self.results) - ok_count} | RAM: {ram} B")
        except Exception as e:
            messagebox.showerror("Lỗi chạy mô phỏng", str(e))

    def export_csv(self):
        if not self.results:
            messagebox.showwarning("Chưa có dữ liệu", "Hãy chạy mô phỏng trước khi xuất CSV.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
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