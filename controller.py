"""
controller.py - Tầng Controller trong kiến trúc MVC.

Kết nối FlashcardModel và FlashcardView, điều phối luồng dữ liệu cho:
- Thống kê Dashboard
- Quản lý Bộ thẻ / Thẻ & Import/Export CSV
- Phiên ôn tập Flashcard theo thuật toán FSRS & điểm ưu tiên NumPy
"""

from __future__ import annotations

from typing import Any

from model import RATING_FORGOT, RATING_MASTERED, RATING_REVIEW, FlashcardModel
from view import FlashcardView


class FlashcardController:
    """Điều phối tương tác giữa Model và View."""

    def __init__(self, model: FlashcardModel, view: FlashcardView) -> None:
        self.model = model
        self.view = view
        self.view.set_controller(self)

        self.selected_deck_id: int | None = None
        self.search_keyword: str = ""

        # Trạng thái phiên học hiện tại
        self.study_queue: list[dict[str, Any]] = []
        self.study_index: int = 0
        self.study_deck_name: str = "Tất cả bộ thẻ"
        self.study_due_only: bool = True
        self.session_stats: dict[str, int] = {
            "done": 0,
            "mastered": 0,
            "review": 0,
            "forgot": 0,
        }

    def start(self) -> None:
        """Khởi tạo dữ liệu ban đầu và hiển thị màn hình chính."""
        decks = self.model.get_decks()
        if decks:
            self.selected_deck_id = decks[0]["id"]
        self.refresh_decks_and_cards()
        self.refresh_dashboard()
        self.view.show_tab("dashboard")

    def on_tab_changed(self, tab_key: str) -> None:
        if tab_key == "dashboard":
            self.refresh_dashboard()
        elif tab_key == "decks":
            self.refresh_decks_and_cards()
        elif tab_key == "study":
            self._sync_study_deck_options()
            self.reload_study_session(self.study_deck_name, due_only=self.study_due_only)

    # ------------------------------------------------------------------
    # Dashboard & Thống kê
    # ------------------------------------------------------------------
    def refresh_dashboard(self) -> None:
        stats = self.model.get_statistics(days=7, weeks=4)
        self.view.update_dashboard(stats)

    # ------------------------------------------------------------------
    # Quản lý Bộ thẻ & Thẻ
    # ------------------------------------------------------------------
    def refresh_decks_and_cards(self) -> None:
        decks = self.model.get_decks()
        deck_ids = [d["id"] for d in decks]
        if self.selected_deck_id not in deck_ids:
            self.selected_deck_id = decks[0]["id"] if decks else None

        self.view.update_decks_list(decks, self.selected_deck_id)

        if self.selected_deck_id is not None:
            deck = self.model.get_deck_by_id(self.selected_deck_id)
            cards = self.model.get_cards_by_deck(self.selected_deck_id, search=self.search_keyword)
            self.view.update_cards_list(deck, cards)
        else:
            self.view.update_cards_list(None, [])

        # Cập nhật badge tổng thẻ đến hạn trên sidebar
        stats = self.model.get_statistics(days=7, weeks=4)
        self.view.due_badge.configure(text=f"Đến hạn hôm nay: {stats['due_today']} thẻ")

    def select_deck(self, deck_id: int) -> None:
        self.selected_deck_id = deck_id
        self.refresh_decks_and_cards()

    def search_cards(self, keyword: str) -> None:
        self.search_keyword = keyword
        if self.selected_deck_id is not None:
            deck = self.model.get_deck_by_id(self.selected_deck_id)
            cards = self.model.get_cards_by_deck(self.selected_deck_id, search=self.search_keyword)
            self.view.update_cards_list(deck, cards)

    def create_deck(self, name: str, subject: str, topic: str) -> None:
        try:
            new_id = self.model.create_deck(name, subject, topic)
            self.selected_deck_id = new_id
            self.refresh_decks_and_cards()
        except ValueError as exc:
            self.view.show_error(str(exc))

    def update_deck(self, deck_id: int, name: str, subject: str, topic: str) -> None:
        try:
            self.model.update_deck(deck_id, name, subject, topic)
            self.refresh_decks_and_cards()
        except ValueError as exc:
            self.view.show_error(str(exc))

    def delete_deck(self, deck_id: int) -> None:
        self.model.delete_deck(deck_id)
        if self.selected_deck_id == deck_id:
            self.selected_deck_id = None
        self.refresh_decks_and_cards()

    def create_card(self, deck_id: int, front: str, back: str) -> None:
        try:
            self.model.create_card(deck_id, front, back)
            self.refresh_decks_and_cards()
        except ValueError as exc:
            self.view.show_error(str(exc))

    def update_card(self, card_id: int, front: str, back: str) -> None:
        try:
            self.model.update_card(card_id, front, back)
            self.refresh_decks_and_cards()
        except ValueError as exc:
            self.view.show_error(str(exc))

    def delete_card(self, card_id: int) -> None:
        self.model.delete_card(card_id)
        self.refresh_decks_and_cards()

    def import_csv(self, file_path: str) -> None:
        try:
            result = self.model.import_csv(file_path)
            self.refresh_decks_and_cards()
            self.refresh_dashboard()
            self.view.show_info(
                f"Import hoàn tất!\n"
                f"• Bộ thẻ mới: {result['created_decks']}\n"
                f"• Thẻ đã thêm: {result['added_cards']}\n"
                f"• Bỏ qua thẻ trùng: {result['skipped_duplicates']}"
            )
        except Exception as exc:
            self.view.show_error(f"Không thể import CSV:\n{exc}")

    def export_csv(self, file_path: str, deck_id: int | None = None) -> None:
        try:
            count = self.model.export_csv(file_path, deck_id=deck_id)
            self.view.show_info(f"Đã xuất {count} thẻ ra file CSV thành công!")
        except Exception as exc:
            self.view.show_error(f"Không thể export CSV:\n{exc}")

    # ------------------------------------------------------------------
    # Phiên ôn tập Flashcard
    # ------------------------------------------------------------------
    def _sync_study_deck_options(self) -> None:
        decks = self.model.get_decks()
        names = [d["name"] for d in decks]
        if self.study_deck_name != "Tất cả bộ thẻ" and self.study_deck_name not in names:
            self.study_deck_name = "Tất cả bộ thẻ"
        self.view.set_study_deck_options(names, selected_name=self.study_deck_name)

    def start_study_for_deck(self, deck_id: int) -> None:
        deck = self.model.get_deck_by_id(deck_id)
        if not deck:
            return
        self.study_deck_name = deck["name"]
        self.study_due_only = True
        self.view.set_study_mode(True)
        self.view.show_tab("study")

    def reload_study_session(self, deck_name: str, due_only: bool = True) -> None:
        self.study_deck_name = deck_name
        self.study_due_only = due_only

        deck_id: int | None = None
        if deck_name != "Tất cả bộ thẻ":
            decks = self.model.get_decks()
            matched = next((d for d in decks if d["name"] == deck_name), None)
            if matched:
                deck_id = matched["id"]

        self.study_queue = self.model.get_study_queue(deck_id=deck_id, due_only=due_only)
        self.study_index = 0
        self.session_stats = {"done": 0, "mastered": 0, "review": 0, "forgot": 0}
        self._display_current_study_card()

    def _display_current_study_card(self) -> None:
        total = len(self.study_queue)
        if self.study_index < total:
            card = self.study_queue[self.study_index]
            intervals = self.model.preview_next_intervals(card)
            self.view.show_study_card(
                card=card,
                current_index=self.study_index,
                total_cards=total,
                intervals=intervals,
                session_stats=self.session_stats,
            )
        else:
            self.view.show_study_card(
                card=None,
                current_index=total,
                total_cards=total,
                intervals=None,
                session_stats=self.session_stats,
            )

    def submit_review(self, rating_code: int) -> None:
        if self.study_index >= len(self.study_queue):
            return
        card = self.study_queue[self.study_index]
        self.model.review_card(card["id"], rating_code)

        self.session_stats["done"] += 1
        if rating_code == RATING_MASTERED:
            self.session_stats["mastered"] += 1
        elif rating_code == RATING_REVIEW:
            self.session_stats["review"] += 1
        elif rating_code == RATING_FORGOT:
            self.session_stats["forgot"] += 1

        self.study_index += 1
        self._display_current_study_card()

        # Cập nhật badge đến hạn ở sidebar
        stats = self.model.get_statistics(days=7, weeks=4)
        self.view.due_badge.configure(text=f"Đến hạn hôm nay: {stats['due_today']} thẻ")
