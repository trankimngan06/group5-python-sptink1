"""
view.py - Tầng View trong kiến trúc MVC.

Sử dụng CustomTkinter để xây dựng giao diện Desktop hiện đại và Matplotlib
(nhúng qua FigureCanvasTkAgg) để vẽ biểu đồ trực quan hóa tiến độ học tập.
View không trực tiếp truy cập SQLite hay thuật toán; mọi thao tác được ủy quyền
cho Controller thông qua callbacks.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Callable

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image, ImageDraw


def _draw_nav_icon(icon_name: str, color: str) -> Image.Image:
    """Vẽ icon sidebar kích thước cố định (supersampled 4x) để căn thẳng hàng chữ."""
    size = 72
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    stroke = 6

    if icon_name == "dashboard":
        draw.rounded_rectangle((10, 38, 24, 62), radius=3, fill=color)
        draw.rounded_rectangle((29, 22, 43, 62), radius=3, fill=color)
        draw.rounded_rectangle((48, 12, 62, 62), radius=3, fill=color)
    elif icon_name == "decks":
        draw.rounded_rectangle((12, 18, 52, 58), radius=8, outline=color, width=stroke)
        draw.rounded_rectangle((22, 10, 60, 48), radius=8, outline=color, width=stroke)
        draw.line((22, 30, 42, 30), fill=color, width=stroke)
        draw.line((22, 42, 38, 42), fill=color, width=stroke)
    elif icon_name == "study":
        draw.ellipse((10, 10, 62, 62), outline=color, width=stroke)
        draw.ellipse((23, 23, 49, 49), outline=color, width=stroke)
        draw.ellipse((32, 32, 40, 40), fill=color)
    elif icon_name == "about":
        draw.ellipse((10, 10, 62, 62), outline=color, width=stroke)
        draw.ellipse((32, 20, 40, 28), fill=color)
        draw.line((36, 33, 36, 52), fill=color, width=stroke)

    return img.resize((18, 18), Image.Resampling.LANCZOS)


STATUS_BADGES = {
    "new": ("Chưa học", "#64748B", "#F1F5F9"),
    "forgot": ("Chưa nhớ", "#DC2626", "#FEE2E2"),
    "review": ("Cần ôn lại", "#D97706", "#FEF3C7"),
    "mastered": ("Đã thuộc", "#059669", "#D1FAE5"),
}


class DeckDialog(ctk.CTkToplevel):
    """Hộp thoại Thêm / Chỉnh sửa Bộ thẻ."""

    def __init__(
        self,
        parent: ctk.CTk,
        title: str,
        initial: dict[str, Any] | None = None,
        on_submit: Callable[[str, str, str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.geometry("460x350")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.on_submit = on_submit
        initial = initial or {}

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=20)

        ctk.CTkLabel(
            container, text=title, font=ctk.CTkFont(size=18, weight="bold")
        ).pack(anchor="w", pady=(0, 14))

        ctk.CTkLabel(container, text="Tên bộ thẻ *").pack(anchor="w")
        self.name_entry = ctk.CTkEntry(container, placeholder_text="VD: Lập trình Python nâng cao")
        self.name_entry.pack(fill="x", pady=(4, 12))
        self.name_entry.insert(0, initial.get("name", ""))

        ctk.CTkLabel(container, text="Môn học").pack(anchor="w")
        self.subject_entry = ctk.CTkEntry(container, placeholder_text="VD: Lập trình Python")
        self.subject_entry.pack(fill="x", pady=(4, 12))
        self.subject_entry.insert(0, initial.get("subject", ""))

        ctk.CTkLabel(container, text="Chủ đề").pack(anchor="w")
        self.topic_entry = ctk.CTkEntry(container, placeholder_text="VD: Cấu trúc dữ liệu & Giải thuật")
        self.topic_entry.pack(fill="x", pady=(4, 18))
        self.topic_entry.insert(0, initial.get("topic", ""))

        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x")
        ctk.CTkButton(
            btn_row,
            text="Hủy",
            fg_color="#64748B",
            hover_color="#475569",
            width=100,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            btn_row,
            text="Lưu bộ thẻ",
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            width=120,
            command=self._handle_save,
        ).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(50, self.name_entry.focus_set)

    def _handle_save(self) -> None:
        if self.on_submit:
            self.on_submit(
                self.name_entry.get(),
                self.subject_entry.get(),
                self.topic_entry.get(),
            )
        self.destroy()


class CardDialog(ctk.CTkToplevel):
    """Hộp thoại Thêm / Chỉnh sửa Thẻ Flashcard."""

    def __init__(
        self,
        parent: ctk.CTk,
        title: str,
        initial: dict[str, Any] | None = None,
        on_submit: Callable[[str, str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.geometry("540x430")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.on_submit = on_submit
        initial = initial or {}

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=20)

        ctk.CTkLabel(
            container, text=title, font=ctk.CTkFont(size=18, weight="bold")
        ).pack(anchor="w", pady=(0, 12))

        ctk.CTkLabel(container, text="Mặt trước (Câu hỏi / Khái niệm) *").pack(anchor="w")
        self.front_text = ctk.CTkTextbox(container, height=110, wrap="word")
        self.front_text.pack(fill="x", pady=(4, 12))
        if initial.get("front"):
            self.front_text.insert("1.0", initial["front"])

        ctk.CTkLabel(container, text="Mặt sau (Đáp án / Giải thích) *").pack(anchor="w")
        self.back_text = ctk.CTkTextbox(container, height=130, wrap="word")
        self.back_text.pack(fill="x", pady=(4, 16))
        if initial.get("back"):
            self.back_text.insert("1.0", initial["back"])

        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x")
        ctk.CTkButton(
            btn_row,
            text="Hủy",
            fg_color="#64748B",
            hover_color="#475569",
            width=100,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            btn_row,
            text="Lưu thẻ",
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            width=120,
            command=self._handle_save,
        ).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(50, self.front_text.focus_set)

    def _handle_save(self) -> None:
        if self.on_submit:
            self.on_submit(
                self.front_text.get("1.0", "end-1c"),
                self.back_text.get("1.0", "end-1c"),
            )
        self.destroy()


class FlashcardView(ctk.CTk):
    """Cửa sổ chính của ứng dụng Flashcard & Theo dõi tiến độ học tập."""

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        self.title("Ôn tập Flashcard & Theo dõi tiến độ - Nhóm 5 (Sư phạm Tin K1)")
        self.geometry("1240x780")
        self.minsize(1040, 680)

        self.controller: Any = None
        self.active_tab = "dashboard"
        self.chart_period = "daily"  # 'daily' | 'weekly'

        self._selected_deck_id: int | None = None
        self._decks_cache: list[dict[str, Any]] = []
        self._last_stats: dict[str, Any] | None = None
        self._study_flipped = False
        self._current_study_card: dict[str, Any] | None = None

        self._pie_canvas: FigureCanvasTkAgg | None = None
        self._bar_canvas: FigureCanvasTkAgg | None = None

        self._build_layout()
        self._bind_shortcuts()

    def set_controller(self, controller: Any) -> None:
        self.controller = controller

    # ------------------------------------------------------------------
    # Xây dựng khung giao diện tổng thể
    # ------------------------------------------------------------------
    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar trái
        self.sidebar = ctk.CTkFrame(self, width=245, corner_radius=0, fg_color=("#F8FAFC", "#0F172A"))
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_frame.pack(fill="x", padx=18, pady=(22, 18))

        ctk.CTkLabel(
            brand_frame,
            text="📚 Flashcard Pro",
            font=ctk.CTkFont(size=21, weight="bold"),
            text_color=("#1E3A8A", "#93C5FD"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand_frame,
            text="Nhóm 5 • Sư phạm Tin K1",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8"),
        ).pack(anchor="w", pady=(2, 0))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        self.nav_icons: dict[str, dict[str, ctk.CTkImage]] = {}
        nav_items = [
            ("dashboard", "Tổng quan & Thống kê"),
            ("decks", "Quản lý Bộ thẻ & Thẻ"),
            ("study", "Học tập (Flashcard)"),
            ("about", "Giới thiệu & Thuật toán"),
        ]
        for key, label in nav_items:
            normal_img = ctk.CTkImage(
                light_image=_draw_nav_icon(key, "#334155"),
                dark_image=_draw_nav_icon(key, "#E2E8F0"),
                size=(18, 18),
            )
            active_white = _draw_nav_icon(key, "#FFFFFF")
            active_img = ctk.CTkImage(
                light_image=active_white,
                dark_image=active_white,
                size=(18, 18),
            )
            self.nav_icons[key] = {"normal": normal_img, "active": active_img}

            btn = ctk.CTkButton(
                self.sidebar,
                text=f" {label}",
                image=normal_img,
                compound="left",
                anchor="w",
                height=42,
                corner_radius=10,
                font=ctk.CTkFont(size=14, weight="bold"),
                fg_color="transparent",
                text_color=("#334155", "#E2E8F0"),
                hover_color=("#E2E8F0", "#1E293B"),
                command=lambda k=key: self.show_tab(k),
            )
            btn.pack(fill="x", padx=14, pady=4)
            self.nav_buttons[key] = btn

        # Footer sidebar
        sidebar_footer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        sidebar_footer.pack(side="bottom", fill="x", padx=16, pady=18)

        self.due_badge = ctk.CTkLabel(
            sidebar_footer,
            text="Đến hạn hôm nay: 0 thẻ",
            fg_color=("#DBEAFE", "#1E3A8A"),
            text_color=("#1E40AF", "#DBEAFE"),
            corner_radius=8,
            height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.due_badge.pack(fill="x", pady=(0, 10))

        self.theme_switch = ctk.CTkSwitch(
            sidebar_footer,
            text="Giao diện Tối",
            command=self._toggle_theme,
            font=ctk.CTkFont(size=13),
        )
        self.theme_switch.pack(anchor="w")

        # Vùng nội dung chính
        self.main_area = ctk.CTkFrame(self, corner_radius=0, fg_color=("#F1F5F9", "#020617"))
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(0, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        self.frames: dict[str, ctk.CTkFrame] = {}
        self._build_dashboard_tab()
        self._build_decks_tab()
        self._build_study_tab()
        self._build_about_tab()

    def _bind_shortcuts(self) -> None:
        self.bind("<space>", self._on_space_key)
        self.bind("1", lambda _e: self._on_rating_key(1))
        self.bind("2", lambda _e: self._on_rating_key(2))
        self.bind("3", lambda _e: self._on_rating_key(3))

    def _is_typing_widget(self) -> bool:
        focused = self.focus_get()
        return isinstance(focused, (tk.Entry, tk.Text, ctk.CTkEntry, ctk.CTkTextbox))

    def _on_space_key(self, _event: tk.Event) -> None:
        if self.active_tab == "study" and not self._is_typing_widget():
            self.flip_study_card()

    def _on_rating_key(self, rating: int) -> None:
        if self.active_tab == "study" and self._study_flipped and not self._is_typing_widget():
            if self.controller:
                self.controller.submit_review(rating)

    def _toggle_theme(self) -> None:
        mode = "Dark" if self.theme_switch.get() == 1 else "Light"
        ctk.set_appearance_mode(mode)
        if self._last_stats:
            self.update_dashboard(self._last_stats)

    def show_tab(self, tab_key: str) -> None:
        self.active_tab = tab_key
        for key, frame in self.frames.items():
            if key == tab_key:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_forget()

        for key, btn in self.nav_buttons.items():
            if key == tab_key:
                btn.configure(
                    fg_color=("#2563EB", "#2563EB"),
                    text_color="#FFFFFF",
                    image=self.nav_icons[key]["active"],
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=("#334155", "#E2E8F0"),
                    image=self.nav_icons[key]["normal"],
                )

        if self.controller:
            self.controller.on_tab_changed(tab_key)

    # ------------------------------------------------------------------
    # TAB 1: Tổng quan & Thống kê
    # ------------------------------------------------------------------
    def _build_dashboard_tab(self) -> None:
        frame = ctk.CTkScrollableFrame(self.main_area, fg_color="transparent")
        self.frames["dashboard"] = frame

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 14))

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.pack(side="left")
        ctk.CTkLabel(
            title_box,
            text="Tổng quan & Tiến độ học tập",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_box,
            text="Phân tích dữ liệu SQLite bằng Pandas & trực quan hóa với Matplotlib",
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8"),
        ).pack(anchor="w")

        actions = ctk.CTkFrame(header, fg_color="transparent")
        actions.pack(side="right")
        ctk.CTkButton(
            actions,
            text="↻ Làm mới",
            width=105,
            fg_color=("#E2E8F0", "#1E293B"),
            text_color=("#1E293B", "#F8FAFC"),
            hover_color=("#CBD5E1", "#334155"),
            command=lambda: self.controller and self.controller.refresh_dashboard(),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            actions,
            text="🎯 Ôn tập ngay",
            width=140,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            command=lambda: self.show_tab("study"),
        ).pack(side="left")

        # 4 thẻ KPI
        kpi_grid = ctk.CTkFrame(frame, fg_color="transparent")
        kpi_grid.pack(fill="x", padx=24, pady=(0, 16))
        for i in range(4):
            kpi_grid.grid_columnconfigure(i, weight=1, uniform="kpi")

        self.kpi_labels: dict[str, tuple[ctk.CTkLabel, ctk.CTkLabel]] = {}
        kpi_defs = [
            ("total", "Tổng kho kiến thức", "#2563EB"),
            ("mastery", "Thẻ đã thuộc / Chưa thuộc", "#059669"),
            ("due", "Thẻ cần ôn hôm nay", "#D97706"),
            ("streak", "Lượt ôn & Chuỗi ngày", "#7C3AED"),
        ]
        for col, (key, caption, accent) in enumerate(kpi_defs):
            card = ctk.CTkFrame(kpi_grid, corner_radius=14, fg_color=("#FFFFFF", "#0F172A"))
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
            ctk.CTkFrame(card, height=4, corner_radius=2, fg_color=accent).pack(fill="x")
            ctk.CTkLabel(
                card,
                text=caption,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("#64748B", "#94A3B8"),
            ).pack(anchor="w", padx=16, pady=(12, 4))
            val_lbl = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=24, weight="bold"))
            val_lbl.pack(anchor="w", padx=16)
            sub_lbl = ctk.CTkLabel(
                card,
                text="",
                font=ctk.CTkFont(size=12),
                text_color=("#475569", "#CBD5E1"),
            )
            sub_lbl.pack(anchor="w", padx=16, pady=(2, 14))
            self.kpi_labels[key] = (val_lbl, sub_lbl)

        # Vùng 2 biểu đồ Matplotlib
        charts_row = ctk.CTkFrame(frame, fg_color="transparent")
        charts_row.pack(fill="x", padx=24, pady=(0, 16))
        charts_row.grid_columnconfigure(0, weight=4, uniform="chart")
        charts_row.grid_columnconfigure(1, weight=6, uniform="chart")

        # Biểu đồ tròn (mức độ ghi nhớ)
        pie_card = ctk.CTkFrame(charts_row, corner_radius=14, fg_color=("#FFFFFF", "#0F172A"))
        pie_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ctk.CTkLabel(
            pie_card,
            text="Mức độ ghi nhớ kiến thức",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        self.pie_container = ctk.CTkFrame(pie_card, fg_color="transparent", height=300)
        self.pie_container.pack(fill="both", expand=True, padx=10, pady=(0, 12))

        # Biểu đồ cột (tiến độ ngày / tuần)
        bar_card = ctk.CTkFrame(charts_row, corner_radius=14, fg_color=("#FFFFFF", "#0F172A"))
        bar_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        bar_header = ctk.CTkFrame(bar_card, fg_color="transparent")
        bar_header.pack(fill="x", padx=16, pady=(14, 4))
        ctk.CTkLabel(
            bar_header,
            text="Tiến độ học tập theo thời gian",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(side="left")
        self.period_seg = ctk.CTkSegmentedButton(
            bar_header,
            values=["Theo ngày (7N)", "Theo tuần (4T)"],
            command=self._on_chart_period_change,
        )
        self.period_seg.set("Theo ngày (7N)")
        self.period_seg.pack(side="right")

        self.bar_container = ctk.CTkFrame(bar_card, fg_color="transparent", height=300)
        self.bar_container.pack(fill="both", expand=True, padx=10, pady=(0, 12))

        # Bảng tiến độ theo từng Bộ thẻ
        deck_prog_card = ctk.CTkFrame(frame, corner_radius=14, fg_color=("#FFFFFF", "#0F172A"))
        deck_prog_card.pack(fill="x", padx=24, pady=(0, 24))
        ctk.CTkLabel(
            deck_prog_card,
            text="Tiến độ ghi nhớ theo từng Bộ thẻ",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(anchor="w", padx=18, pady=(14, 8))
        self.deck_progress_list = ctk.CTkFrame(deck_prog_card, fg_color="transparent")
        self.deck_progress_list.pack(fill="x", padx=18, pady=(0, 16))

    def _on_chart_period_change(self, value: str) -> None:
        self.chart_period = "weekly" if "tuần" in value.lower() else "daily"
        if self._last_stats:
            self._render_bar_chart(self._last_stats)

    def update_dashboard(self, stats: dict[str, Any]) -> None:
        self._last_stats = stats
        self.due_badge.configure(text=f"Đến hạn hôm nay: {stats['due_today']} thẻ")

        self.kpi_labels["total"][0].configure(text=f"{stats['total_cards']} thẻ")
        self.kpi_labels["total"][1].configure(text=f"Thuộc {stats['total_decks']} bộ thẻ")

        self.kpi_labels["mastery"][0].configure(
            text=f"{stats['mastered_cards']} / {stats['not_mastered_cards']}"
        )
        self.kpi_labels["mastery"][1].configure(
            text=f"Tỷ lệ đã thuộc: {stats['mastery_rate']}%"
        )

        self.kpi_labels["due"][0].configure(text=f"{stats['due_today']} thẻ")
        self.kpi_labels["due"][1].configure(
            text=f"Mới: {stats['new_cards']} • Chưa nhớ: {stats['forgot_cards']}"
        )

        self.kpi_labels["streak"][0].configure(text=f"{stats['today_reviews']} lượt")
        self.kpi_labels["streak"][1].configure(
            text=f"Chuỗi: {stats['streak_days']} ngày • Tổng: {stats['total_reviews']}"
        )

        self._render_pie_chart(stats)
        self._render_bar_chart(stats)
        self._render_deck_progress(stats["deck_summary"])

    def _chart_colors(self) -> tuple[str, str, str]:
        is_dark = ctk.get_appearance_mode().lower() == "dark"
        bg = "#0F172A" if is_dark else "#FFFFFF"
        fg = "#E2E8F0" if is_dark else "#1E293B"
        grid = "#334155" if is_dark else "#E2E8F0"
        return bg, fg, grid

    def _render_pie_chart(self, stats: dict[str, Any]) -> None:
        for child in self.pie_container.winfo_children():
            child.destroy()

        bg, fg, _ = self._chart_colors()
        fig = Figure(figsize=(4.4, 3.2), dpi=100, facecolor=bg)
        ax = fig.add_subplot(111)
        ax.set_facecolor(bg)

        counts = [
            stats["mastered_cards"],
            stats["review_cards"],
            stats["forgot_cards"],
            stats["new_cards"],
        ]
        labels = ["Đã thuộc", "Cần ôn lại", "Chưa nhớ", "Chưa học"]
        colors = ["#10B981", "#F59E0B", "#EF4444", "#94A3B8"]

        non_zero = [(c, l, col) for c, l, col in zip(counts, labels, colors) if c > 0]
        if not non_zero:
            ax.text(0.5, 0.5, "Chưa có dữ liệu thẻ", ha="center", va="center", color=fg, fontsize=11)
            ax.axis("off")
        else:
            vals, lbls, cols = zip(*non_zero)
            wedges, texts, autotexts = ax.pie(
                vals,
                labels=lbls,
                colors=cols,
                autopct=lambda p: f"{p:.0f}%" if p >= 5 else "",
                startangle=140,
                pctdistance=0.75,
                wedgeprops={"width": 0.45, "edgecolor": bg, "linewidth": 2},
                textprops={"color": fg, "fontsize": 9},
            )
            for t in autotexts:
                t.set_color("#FFFFFF")
                t.set_fontweight("bold")
            ax.text(
                0,
                0,
                f"{stats['mastery_rate']}%\nĐã thuộc",
                ha="center",
                va="center",
                color=fg,
                fontsize=11,
                fontweight="bold",
            )

        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.pie_container)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._pie_canvas = canvas

    def _render_bar_chart(self, stats: dict[str, Any]) -> None:
        for child in self.bar_container.winfo_children():
            child.destroy()

        bg, fg, grid = self._chart_colors()
        df = stats["weekly_df"] if self.chart_period == "weekly" else stats["daily_df"]

        fig = Figure(figsize=(5.6, 3.2), dpi=100, facecolor=bg)
        ax = fig.add_subplot(111)
        ax.set_facecolor(bg)

        x = list(range(len(df)))
        labels = df["label"].tolist()
        mastered = df["mastered"].to_numpy()
        review = df["review"].to_numpy()
        forgot = df["forgot"].to_numpy()

        if int(df["total"].sum()) == 0:
            ax.bar(x, [0] * len(x), color="#CBD5E1")
            ax.set_ylim(0, 5)
            ax.text(
                (len(x) - 1) / 2 if x else 0,
                2.5,
                "Chưa có lịch sử ôn tập.\nHãy vào mục Học tập để bắt đầu!",
                ha="center",
                va="center",
                color=fg,
                fontsize=10,
            )
        else:
            ax.bar(x, mastered, label="Đã thuộc", color="#10B981", width=0.55)
            ax.bar(x, review, bottom=mastered, label="Cần ôn lại", color="#F59E0B", width=0.55)
            ax.bar(
                x,
                forgot,
                bottom=mastered + review,
                label="Chưa nhớ",
                color="#EF4444",
                width=0.55,
            )
            ax.legend(frameon=False, labelcolor=fg, fontsize=8.5, loc="upper left", ncol=3)

        ax.set_xticks(x)
        ax.set_xticklabels(labels, color=fg, fontsize=8.5)
        ax.tick_params(axis="y", colors=fg, labelsize=8.5)
        ax.yaxis.get_major_locator().set_params(integer=True)
        ax.grid(axis="y", linestyle="--", alpha=0.5, color=grid)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("bottom", "left"):
            ax.spines[spine].set_color(grid)

        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.bar_container)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._bar_canvas = canvas

    def _render_deck_progress(self, deck_summary: list[dict[str, Any]]) -> None:
        for child in self.deck_progress_list.winfo_children():
            child.destroy()

        if not deck_summary:
            ctk.CTkLabel(
                self.deck_progress_list,
                text="Chưa có bộ thẻ nào. Hãy tạo bộ thẻ mới hoặc Import CSV.",
                text_color=("#64748B", "#94A3B8"),
            ).pack(anchor="w", pady=6)
            return

        for item in deck_summary:
            row = ctk.CTkFrame(self.deck_progress_list, fg_color="transparent")
            row.pack(fill="x", pady=5)
            row.grid_columnconfigure(1, weight=1)

            info = item["deck_name"]
            if item["subject"]:
                info += f"  ({item['subject']})"

            ctk.CTkLabel(
                row,
                text=info,
                width=300,
                anchor="w",
                font=ctk.CTkFont(size=13, weight="bold"),
            ).grid(row=0, column=0, sticky="w", padx=(0, 12))

            bar = ctk.CTkProgressBar(row, height=12, progress_color="#10B981")
            bar.set(item["mastery_rate"] / 100.0)
            bar.grid(row=0, column=1, sticky="ew", padx=(0, 12))

            ctk.CTkLabel(
                row,
                text=f"{item['mastered']}/{item['total']} ({item['mastery_rate']}%)",
                width=120,
                anchor="e",
                font=ctk.CTkFont(size=12),
                text_color=("#475569", "#CBD5E1"),
            ).grid(row=0, column=2, sticky="e")

    # ------------------------------------------------------------------
    # TAB 2: Quản lý Bộ thẻ & Thẻ (CRUD + Import/Export CSV)
    # ------------------------------------------------------------------
    def _build_decks_tab(self) -> None:
        frame = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.frames["decks"] = frame
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Toolbar trên cùng
        toolbar = ctk.CTkFrame(frame, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 12))

        ctk.CTkLabel(
            toolbar,
            text="Quản lý Bộ thẻ & Thẻ",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(side="left")

        btn_bar = ctk.CTkFrame(toolbar, fg_color="transparent")
        btn_bar.pack(side="right")

        ctk.CTkButton(
            btn_bar,
            text="📥 Import CSV",
            width=118,
            fg_color=("#E2E8F0", "#1E293B"),
            text_color=("#0F172A", "#F8FAFC"),
            hover_color=("#CBD5E1", "#334155"),
            command=self._handle_import_csv,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_bar,
            text="📤 Export CSV",
            width=118,
            fg_color=("#E2E8F0", "#1E293B"),
            text_color=("#0F172A", "#F8FAFC"),
            hover_color=("#CBD5E1", "#334155"),
            command=self._handle_export_csv,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_bar,
            text="+ Thêm bộ thẻ",
            width=125,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            command=self._open_add_deck_dialog,
        ).pack(side="left", padx=(8, 0))

        # Khu vực 2 cột: Trái (Bộ thẻ) - Phải (Thẻ trong bộ)
        split = ctk.CTkFrame(frame, fg_color="transparent")
        split.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 20))
        split.grid_rowconfigure(0, weight=1)
        split.grid_columnconfigure(0, weight=4, uniform="decksplit")
        split.grid_columnconfigure(1, weight=7, uniform="decksplit")

        # Cột trái: Danh sách Bộ thẻ
        left_panel = ctk.CTkFrame(split, corner_radius=14, fg_color=("#FFFFFF", "#0F172A"))
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left_panel.grid_rowconfigure(1, weight=1)
        left_panel.grid_columnconfigure(0, weight=1)

        left_header = ctk.CTkFrame(left_panel, fg_color="transparent")
        left_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        ctk.CTkLabel(
            left_header,
            text="Danh sách Bộ thẻ",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(side="left")

        deck_ops = ctk.CTkFrame(left_header, fg_color="transparent")
        deck_ops.pack(side="right")
        ctk.CTkButton(
            deck_ops,
            text="Sửa",
            width=54,
            height=28,
            fg_color=("#E2E8F0", "#1E293B"),
            text_color=("#0F172A", "#F8FAFC"),
            hover_color=("#CBD5E1", "#334155"),
            command=self._open_edit_deck_dialog,
        ).pack(side="left", padx=2)
        ctk.CTkButton(
            deck_ops,
            text="Xóa",
            width=54,
            height=28,
            fg_color="#EF4444",
            hover_color="#DC2626",
            command=self._handle_delete_deck,
        ).pack(side="left", padx=2)

        self.deck_list_scroll = ctk.CTkScrollableFrame(left_panel, fg_color="transparent")
        self.deck_list_scroll.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 12))

        # Cột phải: Danh sách Thẻ trong bộ đang chọn
        right_panel = ctk.CTkFrame(split, corner_radius=14, fg_color=("#FFFFFF", "#0F172A"))
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        right_panel.grid_rowconfigure(2, weight=1)
        right_panel.grid_columnconfigure(0, weight=1)

        right_header = ctk.CTkFrame(right_panel, fg_color="transparent")
        right_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))

        self.selected_deck_title = ctk.CTkLabel(
            right_header,
            text="Chọn một bộ thẻ để xem thẻ",
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        self.selected_deck_title.pack(side="left")

        right_btns = ctk.CTkFrame(right_header, fg_color="transparent")
        right_btns.pack(side="right")
        ctk.CTkButton(
            right_btns,
            text="🎯 Học bộ này",
            width=110,
            height=30,
            fg_color="#059669",
            hover_color="#047857",
            command=self._study_selected_deck,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            right_btns,
            text="+ Thêm thẻ",
            width=105,
            height=30,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            command=self._open_add_card_dialog,
        ).pack(side="left")

        search_row = ctk.CTkFrame(right_panel, fg_color="transparent")
        search_row.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))
        self.card_search_entry = ctk.CTkEntry(
            search_row,
            placeholder_text="🔍 Tìm kiếm câu hỏi hoặc đáp án trong bộ thẻ...",
        )
        self.card_search_entry.pack(fill="x", side="left", expand=True)
        self.card_search_entry.bind("<KeyRelease>", self._on_card_search)

        self.card_list_scroll = ctk.CTkScrollableFrame(right_panel, fg_color="transparent")
        self.card_list_scroll.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))

    def update_decks_list(self, decks: list[dict[str, Any]], selected_deck_id: int | None) -> None:
        self._decks_cache = decks
        self._selected_deck_id = selected_deck_id

        for child in self.deck_list_scroll.winfo_children():
            child.destroy()

        if not decks:
            ctk.CTkLabel(
                self.deck_list_scroll,
                text="Chưa có bộ thẻ nào.\nNhấn '+ Thêm bộ thẻ' để tạo mới.",
                text_color=("#64748B", "#94A3B8"),
            ).pack(pady=30)
            self.selected_deck_title.configure(text="Chưa có bộ thẻ")
            return

        for deck in decks:
            is_selected = deck["id"] == selected_deck_id
            fg = ("#EFF6FF", "#1E3A8A") if is_selected else ("#F8FAFC", "#1E293B")
            border_c = ("#2563EB", "#60A5FA") if is_selected else ("#E2E8F0", "#334155")

            item = ctk.CTkFrame(
                self.deck_list_scroll,
                corner_radius=10,
                fg_color=fg,
                border_width=2 if is_selected else 1,
                border_color=border_c,
            )
            item.pack(fill="x", pady=4)

            btn = ctk.CTkButton(
                item,
                text=deck["name"],
                anchor="w",
                fg_color="transparent",
                hover_color=("#DBEAFE", "#1D4ED8"),
                text_color=("#0F172A", "#F8FAFC"),
                font=ctk.CTkFont(size=14, weight="bold"),
                command=lambda did=deck["id"]: self.controller and self.controller.select_deck(did),
            )
            btn.pack(fill="x", padx=8, pady=(6, 0))

            meta_parts = [p for p in (deck["subject"], deck["topic"]) if p]
            meta_text = " • ".join(meta_parts) if meta_parts else "Chưa phân môn học"
            ctk.CTkLabel(
                item,
                text=meta_text,
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8"),
                anchor="w",
            ).pack(fill="x", padx=14)

            stats_text = (
                f"Tổng: {deck['total_cards']}  |  "
                f"Đã thuộc: {deck['mastered_cards']}  |  "
                f"Đến hạn: {deck['due_cards']}"
            )
            ctk.CTkLabel(
                item,
                text=stats_text,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=("#2563EB", "#93C5FD"),
                anchor="w",
            ).pack(fill="x", padx=14, pady=(2, 8))

    def update_cards_list(self, deck: dict[str, Any] | None, cards: list[dict[str, Any]]) -> None:
        for child in self.card_list_scroll.winfo_children():
            child.destroy()

        if not deck:
            self.selected_deck_title.configure(text="Chọn một bộ thẻ để xem danh sách thẻ")
            return

        self.selected_deck_title.configure(text=f"{deck['name']} ({len(cards)} thẻ)")

        if not cards:
            ctk.CTkLabel(
                self.card_list_scroll,
                text="Bộ thẻ chưa có thẻ nào (hoặc không khớp từ khóa tìm kiếm).",
                text_color=("#64748B", "#94A3B8"),
            ).pack(pady=30)
            return

        for idx, card in enumerate(cards, start=1):
            box = ctk.CTkFrame(
                self.card_list_scroll,
                corner_radius=10,
                fg_color=("#F8FAFC", "#1E293B"),
                border_width=1,
                border_color=("#E2E8F0", "#334155"),
            )
            box.pack(fill="x", pady=5)

            top_row = ctk.CTkFrame(box, fg_color="transparent")
            top_row.pack(fill="x", padx=12, pady=(8, 4))

            status_key = card.get("mastery_status", "new")
            st_label, st_fg, st_bg = STATUS_BADGES.get(status_key, STATUS_BADGES["new"])
            ctk.CTkLabel(
                top_row,
                text=f"#{idx}",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("#64748B", "#94A3B8"),
            ).pack(side="left")

            ctk.CTkLabel(
                top_row,
                text=f" {st_label} ",
                fg_color=st_bg,
                text_color=st_fg,
                corner_radius=6,
                font=ctk.CTkFont(size=11, weight="bold"),
            ).pack(side="left", padx=8)

            ctk.CTkLabel(
                top_row,
                text=f"Đã ôn: {card['review_count']} lần",
                font=ctk.CTkFont(size=11),
                text_color=("#64748B", "#94A3B8"),
            ).pack(side="left")

            ctk.CTkButton(
                top_row,
                text="Xóa",
                width=52,
                height=24,
                fg_color="#EF4444",
                hover_color="#DC2626",
                font=ctk.CTkFont(size=11),
                command=lambda cid=card["id"]: self._handle_delete_card(cid),
            ).pack(side="right", padx=(4, 0))

            ctk.CTkButton(
                top_row,
                text="Sửa",
                width=52,
                height=24,
                fg_color=("#E2E8F0", "#334155"),
                text_color=("#0F172A", "#F8FAFC"),
                hover_color=("#CBD5E1", "#475569"),
                font=ctk.CTkFont(size=11),
                command=lambda c=card: self._open_edit_card_dialog(c),
            ).pack(side="right")

            ctk.CTkLabel(
                box,
                text=f"Hỏi: {card['front']}",
                font=ctk.CTkFont(size=13, weight="bold"),
                anchor="w",
                justify="left",
                wraplength=540,
            ).pack(fill="x", padx=12, pady=(2, 2))

            ctk.CTkLabel(
                box,
                text=f"Đáp: {card['back']}",
                font=ctk.CTkFont(size=12),
                text_color=("#475569", "#CBD5E1"),
                anchor="w",
                justify="left",
                wraplength=540,
            ).pack(fill="x", padx=12, pady=(0, 10))

    def _on_card_search(self, _event: tk.Event) -> None:
        if self.controller:
            self.controller.search_cards(self.card_search_entry.get())

    def _open_add_deck_dialog(self) -> None:
        DeckDialog(
            self,
            "Thêm bộ thẻ mới",
            on_submit=lambda n, s, t: self.controller and self.controller.create_deck(n, s, t),
        )

    def _open_edit_deck_dialog(self) -> None:
        if not self._selected_deck_id:
            self.show_warning("Vui lòng chọn một bộ thẻ để chỉnh sửa.")
            return
        deck = next((d for d in self._decks_cache if d["id"] == self._selected_deck_id), None)
        if not deck:
            return
        DeckDialog(
            self,
            "Chỉnh sửa bộ thẻ",
            initial=deck,
            on_submit=lambda n, s, t: self.controller
            and self.controller.update_deck(self._selected_deck_id, n, s, t),
        )

    def _handle_delete_deck(self) -> None:
        if not self._selected_deck_id:
            self.show_warning("Vui lòng chọn một bộ thẻ để xóa.")
            return
        if messagebox.askyesno("Xác nhận xóa", "Xóa bộ thẻ này sẽ xóa toàn bộ thẻ bên trong. Bạn chắc chắn chứ?"):
            if self.controller:
                self.controller.delete_deck(self._selected_deck_id)

    def _open_add_card_dialog(self) -> None:
        if not self._selected_deck_id:
            self.show_warning("Vui lòng chọn một bộ thẻ trước khi thêm thẻ.")
            return
        CardDialog(
            self,
            "Thêm thẻ Flashcard mới",
            on_submit=lambda f, b: self.controller
            and self.controller.create_card(self._selected_deck_id, f, b),
        )

    def _open_edit_card_dialog(self, card: dict[str, Any]) -> None:
        CardDialog(
            self,
            "Chỉnh sửa thẻ Flashcard",
            initial=card,
            on_submit=lambda f, b: self.controller and self.controller.update_card(card["id"], f, b),
        )

    def _handle_delete_card(self, card_id: int) -> None:
        if messagebox.askyesno("Xác nhận xóa", "Bạn có chắc muốn xóa thẻ này?"):
            if self.controller:
                self.controller.delete_card(card_id)

    def _handle_import_csv(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Chọn file CSV chứa danh sách Flashcard",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if file_path and self.controller:
            self.controller.import_csv(file_path)

    def _handle_export_csv(self) -> None:
        file_path = filedialog.asksaveasfilename(
            title="Lưu file CSV Flashcard",
            defaultextension=".csv",
            initialfile="flashcard_export.csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if file_path and self.controller:
            export_only_selected = False
            if self._selected_deck_id:
                export_only_selected = messagebox.askyesno(
                    "Phạm vi Export",
                    "Chọn 'Yes' để chỉ xuất bộ thẻ đang chọn.\nChọn 'No' để xuất tất cả các bộ thẻ.",
                )
            deck_id = self._selected_deck_id if export_only_selected else None
            self.controller.export_csv(file_path, deck_id)

    def _study_selected_deck(self) -> None:
        if self.controller and self._selected_deck_id:
            self.controller.start_study_for_deck(self._selected_deck_id)

    # ------------------------------------------------------------------
    # TAB 3: Học tập (Flashcard & Đánh giá FSRS)
    # ------------------------------------------------------------------
    def _build_study_tab(self) -> None:
        frame = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.frames["study"] = frame
        frame.grid_rowconfigure(2, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Top control bar
        top_bar = ctk.CTkFrame(frame, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", padx=28, pady=(20, 10))

        ctk.CTkLabel(
            top_bar,
            text="Ôn tập Flashcard thông minh",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(side="left")

        controls = ctk.CTkFrame(top_bar, fg_color="transparent")
        controls.pack(side="right")

        self.study_deck_var = ctk.StringVar(value="Tất cả bộ thẻ")
        self.study_deck_menu = ctk.CTkOptionMenu(
            controls,
            variable=self.study_deck_var,
            values=["Tất cả bộ thẻ"],
            width=210,
            command=lambda _v: self._trigger_reload_study(),
        )
        self.study_deck_menu.pack(side="left", padx=(0, 10))

        self.study_mode_seg = ctk.CTkSegmentedButton(
            controls,
            values=["Thẻ đến hạn (FSRS)", "Tất cả thẻ (NumPy)"],
            command=lambda _v: self._trigger_reload_study(),
        )
        self.study_mode_seg.set("Thẻ đến hạn (FSRS)")
        self.study_mode_seg.pack(side="left")

        # Thanh tiến trình phiên học
        prog_bar_box = ctk.CTkFrame(frame, fg_color="transparent")
        prog_bar_box.grid(row=1, column=0, sticky="ew", padx=28, pady=(0, 10))
        prog_bar_box.grid_columnconfigure(0, weight=1)

        self.study_progress_bar = ctk.CTkProgressBar(prog_bar_box, height=10, progress_color="#2563EB")
        self.study_progress_bar.set(0)
        self.study_progress_bar.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        self.study_counter_label = ctk.CTkLabel(
            prog_bar_box,
            text="0 / 0 thẻ",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.study_counter_label.grid(row=0, column=1)

        # Thẻ trung tâm
        self.study_card_frame = ctk.CTkFrame(
            frame,
            corner_radius=18,
            fg_color=("#FFFFFF", "#0F172A"),
            border_width=2,
            border_color=("#E2E8F0", "#1E293B"),
        )
        self.study_card_frame.grid(row=2, column=0, sticky="nsew", padx=64, pady=(4, 14))
        self.study_card_frame.grid_rowconfigure(2, weight=1)
        self.study_card_frame.grid_columnconfigure(0, weight=1)

        meta_bar = ctk.CTkFrame(self.study_card_frame, fg_color="transparent")
        meta_bar.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 8))

        self.card_deck_tag = ctk.CTkLabel(
            meta_bar,
            text="",
            fg_color=("#DBEAFE", "#1E3A8A"),
            text_color=("#1E40AF", "#DBEAFE"),
            corner_radius=8,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.card_deck_tag.pack(side="left")

        self.card_algo_tag = ctk.CTkLabel(
            meta_bar,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8"),
        )
        self.card_algo_tag.pack(side="right")

        self.card_side_label = ctk.CTkLabel(
            self.study_card_frame,
            text="MẶT TRƯỚC — CÂU HỎI",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#2563EB", "#60A5FA"),
        )
        self.card_side_label.grid(row=1, column=0, pady=(12, 4))

        self.card_content_label = ctk.CTkLabel(
            self.study_card_frame,
            text="",
            font=ctk.CTkFont(size=22, weight="bold"),
            wraplength=760,
            justify="center",
        )
        self.card_content_label.grid(row=2, column=0, padx=36, pady=12, sticky="nsew")

        self.card_answer_hint = ctk.CTkLabel(
            self.study_card_frame,
            text="Nhấn 'Lật thẻ' hoặc phím Space để xem đáp án",
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8"),
        )
        self.card_answer_hint.grid(row=3, column=0, pady=(0, 12))

        self.flip_btn = ctk.CTkButton(
            self.study_card_frame,
            text="🔄  Lật thẻ (Space)",
            height=44,
            width=220,
            corner_radius=10,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            command=self.flip_study_card,
        )
        self.flip_btn.grid(row=4, column=0, pady=(0, 22))

        # Thanh nút đánh giá dưới cùng
        self.rating_bar = ctk.CTkFrame(frame, fg_color="transparent")
        self.rating_bar.grid(row=3, column=0, sticky="ew", padx=64, pady=(0, 22))
        for col in range(3):
            self.rating_bar.grid_columnconfigure(col, weight=1, uniform="rate")

        self.rate_buttons: dict[int, ctk.CTkButton] = {}
        rate_specs = [
            (1, "😟 Chưa nhớ (1)", "#EF4444", "#DC2626"),
            (2, "🤔 Cần ôn lại (2)", "#F59E0B", "#D97706"),
            (3, "✅ Đã thuộc (3)", "#10B981", "#059669"),
        ]
        for col, (code, label, fg_c, hover_c) in enumerate(rate_specs):
            btn = ctk.CTkButton(
                self.rating_bar,
                text=label,
                height=52,
                corner_radius=12,
                font=ctk.CTkFont(size=15, weight="bold"),
                fg_color=fg_c,
                hover_color=hover_c,
                state="disabled",
                command=lambda r=code: self.controller and self.controller.submit_review(r),
            )
            btn.grid(row=0, column=col, sticky="ew", padx=6)
            self.rate_buttons[code] = btn

    def set_study_deck_options(self, deck_names: list[str], selected_name: str = "Tất cả bộ thẻ") -> None:
        values = ["Tất cả bộ thẻ"] + deck_names
        self.study_deck_menu.configure(values=values)
        if selected_name in values:
            self.study_deck_var.set(selected_name)
        else:
            self.study_deck_var.set("Tất cả bộ thẻ")

    def set_study_mode(self, due_only: bool) -> None:
        self.study_mode_seg.set("Thẻ đến hạn (FSRS)" if due_only else "Tất cả thẻ (NumPy)")

    def _trigger_reload_study(self) -> None:
        if self.controller:
            due_only = "đến hạn" in self.study_mode_seg.get().lower()
            self.controller.reload_study_session(self.study_deck_var.get(), due_only=due_only)

    def show_study_card(
        self,
        card: dict[str, Any] | None,
        current_index: int,
        total_cards: int,
        intervals: dict[int, str] | None = None,
        session_stats: dict[str, int] | None = None,
    ) -> None:
        self._current_study_card = card
        self._study_flipped = False

        if total_cards > 0:
            self.study_progress_bar.set(current_index / total_cards)
            self.study_counter_label.configure(text=f"Thẻ {min(current_index + 1, total_cards)} / {total_cards}")
        else:
            self.study_progress_bar.set(1.0 if session_stats and session_stats.get("done", 0) > 0 else 0.0)
            self.study_counter_label.configure(text="0 / 0 thẻ")

        if not card:
            done_cnt = session_stats.get("done", 0) if session_stats else 0
            if done_cnt > 0:
                msg = (
                    f"🎉 Bạn đã hoàn thành {done_cnt} thẻ trong phiên học!\n\n"
                    f"Đã thuộc: {session_stats.get('mastered', 0)}  •  "
                    f"Cần ôn lại: {session_stats.get('review', 0)}  •  "
                    f"Chưa nhớ: {session_stats.get('forgot', 0)}"
                )
            else:
                msg = (
                    "🎯 Hiện không có thẻ nào đến hạn ôn tập.\n\n"
                    "Bạn có thể chuyển sang chế độ 'Tất cả thẻ (NumPy)' ở góc trên\n"
                    "để luyện tập tự do theo thứ tự ưu tiên!"
                )
            self.card_deck_tag.configure(text=" Hoàn thành ")
            self.card_algo_tag.configure(text="")
            self.card_side_label.configure(text="TRẠNG THÁI ÔN TẬP")
            self.card_content_label.configure(text=msg, font=ctk.CTkFont(size=18, weight="bold"))
            self.card_answer_hint.configure(text="")
            self.flip_btn.configure(state="disabled", text="Không có thẻ")
            for btn in self.rate_buttons.values():
                btn.configure(state="disabled")
            self._reset_rating_labels()
            return

        deck_info = f"  {card['deck_name']}"
        if card.get("deck_subject"):
            deck_info += f" • {card['deck_subject']}"
        deck_info += "  "
        self.card_deck_tag.configure(text=deck_info)

        ret_text = f"{card['retrievability']}%" if card.get("retrievability") is not None else "Mới"
        self.card_algo_tag.configure(
            text=f"Ưu tiên NumPy: {card.get('priority_score', 0):.2f}  |  Khả năng nhớ: {ret_text}"
        )

        self.card_side_label.configure(
            text="MẶT TRƯỚC — CÂU HỎI",
            text_color=("#2563EB", "#60A5FA"),
        )
        self.card_content_label.configure(text=card["front"], font=ctk.CTkFont(size=22, weight="bold"))
        self.card_answer_hint.configure(text="Nhấn 'Lật thẻ' hoặc phím Space để xem đáp án")
        self.flip_btn.configure(state="normal", text="🔄  Lật thẻ (Space)")

        intervals = intervals or {}
        self.rate_buttons[1].configure(
            text=f"😟 Chưa nhớ (1)\n[{intervals.get(1, '...')}]", state="disabled"
        )
        self.rate_buttons[2].configure(
            text=f"🤔 Cần ôn lại (2)\n[{intervals.get(2, '...')}]", state="disabled"
        )
        self.rate_buttons[3].configure(
            text=f"✅ Đã thuộc (3)\n[{intervals.get(3, '...')}]", state="disabled"
        )

    def _reset_rating_labels(self) -> None:
        self.rate_buttons[1].configure(text="😟 Chưa nhớ (1)")
        self.rate_buttons[2].configure(text="🤔 Cần ôn lại (2)")
        self.rate_buttons[3].configure(text="✅ Đã thuộc (3)")

    def flip_study_card(self) -> None:
        if not self._current_study_card:
            return
        self._study_flipped = not self._study_flipped
        if self._study_flipped:
            self.card_side_label.configure(
                text="MẶT SAU — ĐÁP ÁN",
                text_color=("#059669", "#34D399"),
            )
            self.card_content_label.configure(
                text=self._current_study_card["back"],
                font=ctk.CTkFont(size=20),
            )
            self.card_answer_hint.configure(
                text="Hãy đánh giá mức độ ghi nhớ của bạn bằng 3 nút bên dưới (hoặc phím 1, 2, 3)"
            )
            self.flip_btn.configure(text="↩️  Xem lại câu hỏi (Space)")
            for btn in self.rate_buttons.values():
                btn.configure(state="normal")
        else:
            self.card_side_label.configure(
                text="MẶT TRƯỚC — CÂU HỎI",
                text_color=("#2563EB", "#60A5FA"),
            )
            self.card_content_label.configure(
                text=self._current_study_card["front"],
                font=ctk.CTkFont(size=22, weight="bold"),
            )
            self.card_answer_hint.configure(text="Nhấn 'Lật thẻ' hoặc phím Space để xem đáp án")
            self.flip_btn.configure(text="🔄  Lật thẻ (Space)")

    # ------------------------------------------------------------------
    # TAB 4: Giới thiệu dự án & Thuật toán
    # ------------------------------------------------------------------
    def _build_about_tab(self) -> None:
        frame = ctk.CTkScrollableFrame(self.main_area, fg_color="transparent")
        self.frames["about"] = frame

        box = ctk.CTkFrame(frame, corner_radius=14, fg_color=("#FFFFFF", "#0F172A"))
        box.pack(fill="x", padx=28, pady=24)

        ctk.CTkLabel(
            box,
            text="Ứng dụng hỗ trợ ôn tập Flashcard & Theo dõi tiến độ học tập",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(anchor="w", padx=24, pady=(22, 6))

        ctk.CTkLabel(
            box,
            text="Bài tập lớn môn Lập trình Python — Nhóm 5 — Lớp Sư phạm Tin K1",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#2563EB", "#60A5FA"),
        ).pack(anchor="w", padx=24, pady=(0, 16))

        sections = [
            (
                "👥 Thành viên Nhóm 5",
                "1. Trần Thị Kim Ngân (MSSV: 24DH300012) — Nhóm trưởng\n"
                "2. Phạm Việt Anh (MSSV: 24DH300001) — Thành viên\n"
                "3. Ngô Văn Hùng (MSSV: 24DH300023) — Thành viên",
            ),
            (
                "⚙️ Kiến trúc & Công nghệ sử dụng",
                "• Kiến trúc MVC: Tách biệt Model (model.py), View (view.py), Controller (controller.py) và main.py.\n"
                "• Cơ sở dữ liệu SQLite: Lưu trữ Bộ thẻ, Thẻ và Lịch sử học tập (data/flashcard.db).\n"
                "• Thuật toán lặp lại ngắt quãng py-fsrs (fsrs): Tự động tính độ ổn định (stability), độ khó (difficulty) và thời điểm ôn tập tiếp theo.\n"
                "• NumPy: Vector hóa tính toán điểm ưu tiên xuất hiện thẻ dựa trên thời gian quá hạn, xác suất nhớ và lịch sử quên.\n"
                "• Pandas & Matplotlib: Đọc dữ liệu lịch sử từ SQLite ra DataFrame để thống kê theo ngày/tuần và vẽ biểu đồ trực quan.\n"
                "• Giao diện Desktop: CustomTkinter hỗ trợ chế độ Sáng/Tối và phím tắt ôn tập nhanh (Space, 1, 2, 3).",
            ),
            (
                "⌨️ Phím tắt nhanh trong màn hình Học tập",
                "• Phím Space: Lật thẻ giữa Mặt trước (Câu hỏi) và Mặt sau (Đáp án)\n"
                "• Phím 1: Đánh giá 'Chưa nhớ' (FSRS Again)\n"
                "• Phím 2: Đánh giá 'Cần ôn lại' (FSRS Hard)\n"
                "• Phím 3: Đánh giá 'Đã thuộc' (FSRS Good)",
            ),
        ]

        for title, body in sections:
            ctk.CTkLabel(
                box,
                text=title,
                font=ctk.CTkFont(size=16, weight="bold"),
            ).pack(anchor="w", padx=24, pady=(10, 4))
            ctk.CTkLabel(
                box,
                text=body,
                font=ctk.CTkFont(size=13),
                justify="left",
                wraplength=880,
                text_color=("#334155", "#CBD5E1"),
            ).pack(anchor="w", padx=24, pady=(0, 12))

    # ------------------------------------------------------------------
    # Thông báo UI
    # ------------------------------------------------------------------
    def show_info(self, message: str, title: str = "Thông báo") -> None:
        messagebox.showinfo(title, message)

    def show_warning(self, message: str, title: str = "Cảnh báo") -> None:
        messagebox.showwarning(title, message)

    def show_error(self, message: str, title: str = "Lỗi") -> None:
        messagebox.showerror(title, message)
