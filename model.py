"""
model.py - Tầng Model trong kiến trúc MVC.

Chịu trách nhiệm:
- Lưu trữ và truy vấn dữ liệu SQLite (Bộ thẻ, Thẻ, Lịch sử học tập).
- Import/Export dữ liệu CSV bằng Pandas.
- Tính toán lịch ôn tập ngắt quãng bằng thuật toán FSRS (thư viện `fsrs`).
- Tính điểm ưu tiên xuất hiện thẻ bằng NumPy.
- Tổng hợp dữ liệu thống kê học tập theo ngày/tuần bằng Pandas DataFrame.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

import fsrs
import numpy as np
import pandas as pd

#hằng số mức đánh giá 
RATING_FORGOT = 1  # Chưa nhớ -> Rating.Again
RATING_REVIEW = 2  # Cần ôn lại -> Rating.Hard
RATING_MASTERED = 3  # Đã thuộc -> Rating.Good

RATING_LABELS = {
    RATING_FORGOT: "Chưa nhớ",
    RATING_REVIEW: "Cần ôn lại",
    RATING_MASTERED: "Đã thuộc",
}

FSRS_RATING_MAP = {
    RATING_FORGOT: fsrs.Rating.Again,
    RATING_REVIEW: fsrs.Rating.Hard,
    RATING_MASTERED: fsrs.Rating.Good,
}

MASTERY_STATUS_MAP = { 
    RATING_FORGOT: "forgot",
    RATING_REVIEW: "review",
    RATING_MASTERED: "mastered",
}

MASTERY_LABELS = {
    "new": "Chưa học",
    "forgot": "Chưa nhớ",
    "review": "Cần ôn lại",
    "mastered": "Đã thuộc",
}


def utc_now() -> datetime:
    """Trả về thời điểm hiện tại theo UTC."""
    return datetime.now(timezone.utc)


def to_iso_utc(dt: datetime | None) -> str | None:
    """Chuyển datetime sang chuỗi ISO-8601 UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def from_iso_utc(value: str | None) -> datetime | None:
    """Chuyển chuỗi ISO-8601 về datetime UTC."""
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_interval_vi(due: datetime, now: datetime) -> str:
    """Định dạng khoảng thời gian đến lần ôn tiếp theo bằng tiếng Việt."""
    seconds = max(0, int((due - now).total_seconds()))
    if seconds < 60:
        return "< 1 phút"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} phút"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} giờ"
    days = round(seconds / 86400)
    if days < 30:
        return f"{days} ngày"
    months = round(days / 30)
    if months < 12:
        return f"{months} tháng"
    years = round(days / 365, 1)
    return f"{years} năm"


class FlashcardModel:
    """Quản lý dữ liệu SQLite, thuật toán FSRS, điểm ưu tiên NumPy và thống kê Pandas."""

    def __init__(self, db_path: str | None = None, sample_csv_path: str | None = None) -> None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        data_dir = os.path.join(base_dir, "data")
        os.makedirs(data_dir, exist_ok=True)

        self.db_path = db_path or os.path.join(data_dir, "flashcard.db")
        self.sample_csv_path = sample_csv_path or os.path.join(data_dir, "the_flashcard.csv")
        self.scheduler = fsrs.Scheduler()

        self._init_db()
        self._seed_sample_data_if_empty()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS decks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    subject TEXT NOT NULL DEFAULT '',
                    topic TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS cards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    deck_id INTEGER NOT NULL,
                    front TEXT NOT NULL,
                    back TEXT NOT NULL,
                    fsrs_state INTEGER NOT NULL DEFAULT 1,
                    fsrs_step INTEGER,
                    fsrs_stability REAL,
                    fsrs_difficulty REAL,
                    fsrs_due TEXT NOT NULL,
                    fsrs_last_review TEXT,
                    mastery_status TEXT NOT NULL DEFAULT 'new',
                    review_count INTEGER NOT NULL DEFAULT 0,
                    last_rating INTEGER,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (deck_id) REFERENCES decks(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS review_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    card_id INTEGER NOT NULL,
                    deck_id INTEGER NOT NULL,
                    rating INTEGER NOT NULL,
                    rating_label TEXT NOT NULL,
                    reviewed_at TEXT NOT NULL,
                    retrievability REAL NOT NULL,
                    priority_score REAL NOT NULL,
                    next_due TEXT NOT NULL,
                    FOREIGN KEY (card_id) REFERENCES cards(id) ON DELETE CASCADE,
                    FOREIGN KEY (deck_id) REFERENCES decks(id) ON DELETE CASCADE
                );
                """
            )

    def _seed_sample_data_if_empty(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM decks").fetchone()[0]
        if count == 0 and os.path.exists(self.sample_csv_path):
            self.import_csv(self.sample_csv_path)

    # ------------------------------------------------------------------
    # Quản lý Bộ thẻ (Decks)
    # ------------------------------------------------------------------
    def get_decks(self) -> list[dict[str, Any]]:
        now_iso = to_iso_utc(utc_now())
        query = """
            SELECT
                d.id,
                d.name,
                d.subject,
                d.topic,
                d.created_at,
                COUNT(c.id) AS total_cards,
                SUM(CASE WHEN c.mastery_status = 'mastered' THEN 1 ELSE 0 END) AS mastered_cards,
                SUM(CASE WHEN c.mastery_status = 'review' THEN 1 ELSE 0 END) AS review_cards,
                SUM(CASE WHEN c.mastery_status = 'forgot' THEN 1 ELSE 0 END) AS forgot_cards,
                SUM(CASE WHEN c.mastery_status = 'new' THEN 1 ELSE 0 END) AS new_cards,
                SUM(CASE WHEN c.id IS NOT NULL AND c.fsrs_due <= ? THEN 1 ELSE 0 END) AS due_cards
            FROM decks d
            LEFT JOIN cards c ON d.id = c.deck_id
            GROUP BY d.id
            ORDER BY d.id ASC
        """
        with self._connect() as conn:
            rows = conn.execute(query, (now_iso,)).fetchall()
        return [dict(row) for row in rows]

    def get_deck_by_id(self, deck_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM decks WHERE id = ?", (deck_id,)).fetchone()
        return dict(row) if row else None

    def create_deck(self, name: str, subject: str = "", topic: str = "") -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Tên bộ thẻ không được để trống.")
        now_iso = to_iso_utc(utc_now())
        with self._connect() as conn:
            try:
                cur = conn.execute(
                    "INSERT INTO decks (name, subject, topic, created_at) VALUES (?, ?, ?, ?)",
                    (clean_name, subject.strip(), topic.strip(), now_iso),
                )
                return int(cur.lastrowid)
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Bộ thẻ '{clean_name}' đã tồn tại.") from exc

    def update_deck(self, deck_id: int, name: str, subject: str = "", topic: str = "") -> None:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Tên bộ thẻ không được để trống.")
        with self._connect() as conn:
            try:
                conn.execute(
                    "UPDATE decks SET name = ?, subject = ?, topic = ? WHERE id = ?",
                    (clean_name, subject.strip(), topic.strip(), deck_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Bộ thẻ '{clean_name}' đã tồn tại.") from exc

    def delete_deck(self, deck_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM decks WHERE id = ?", (deck_id,))

    def _get_or_create_deck(self, name: str, subject: str, topic: str) -> int:
        clean_name = name.strip()
        with self._connect() as conn:
            row = conn.execute("SELECT id FROM decks WHERE name = ?", (clean_name,)).fetchone()
            if row:
                return int(row["id"])
        return self.create_deck(clean_name, subject, topic)

    # ------------------------------------------------------------------
    # Quản lý Thẻ (Cards)
    # ------------------------------------------------------------------
    def get_cards_by_deck(self, deck_id: int, search: str = "") -> list[dict[str, Any]]:
        params: list[Any] = [deck_id]
        sql = "SELECT * FROM cards WHERE deck_id = ?"
        if search.strip():
            sql += " AND (front LIKE ? OR back LIKE ?)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])
        sql += " ORDER BY id ASC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def get_card_by_id(self, card_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
        return dict(row) if row else None

    def create_card(self, deck_id: int, front: str, back: str) -> int:
        clean_front = front.strip()
        clean_back = back.strip()
        if not clean_front or not clean_back:
            raise ValueError("Mặt trước và mặt sau của thẻ không được để trống.")

        now = utc_now()
        fsrs_card = fsrs.Card(due=now)
        now_iso = to_iso_utc(now)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO cards (
                    deck_id, front, back, fsrs_state, fsrs_step,
                    fsrs_stability, fsrs_difficulty, fsrs_due,
                    fsrs_last_review, mastery_status, review_count,
                    last_rating, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', 0, NULL, ?)
                """,
                (
                    deck_id,
                    clean_front,
                    clean_back,
                    int(fsrs_card.state.value),
                    fsrs_card.step,
                    fsrs_card.stability,
                    fsrs_card.difficulty,
                    to_iso_utc(fsrs_card.due),
                    to_iso_utc(fsrs_card.last_review),
                    now_iso,
                ),
            )
            return int(cur.lastrowid)

    def update_card(self, card_id: int, front: str, back: str) -> None:
        clean_front = front.strip()
        clean_back = back.strip()
        if not clean_front or not clean_back:
            raise ValueError("Mặt trước và mặt sau của thẻ không được để trống.")
        with self._connect() as conn:
            conn.execute(
                "UPDATE cards SET front = ?, back = ? WHERE id = ?",
                (clean_front, clean_back, card_id),
            )

    def delete_card(self, card_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM cards WHERE id = ?", (card_id,))

    # ------------------------------------------------------------------
    # Import / Export CSV bằng Pandas
    # ------------------------------------------------------------------
    def import_csv(self, file_path: str) -> dict[str, int]:
        """Import danh sách bộ thẻ và thẻ từ file CSV bằng Pandas."""
        df = pd.read_csv(file_path, encoding="utf-8-sig", dtype=str).fillna("")
        rename_map = {
            "tên bộ thẻ": "deck_name",
            "ten bo the": "deck_name",
            "bộ thẻ": "deck_name",
            "deck": "deck_name",
            "môn học": "subject",
            "mon hoc": "subject",
            "chủ đề": "topic",
            "chu de": "topic",
            "mặt trước": "front",
            "mat truoc": "front",
            "câu hỏi": "front",
            "cau hoi": "front",
            "question": "front",
            "mặt sau": "back",
            "mat sau": "back",
            "đáp án": "back",
            "dap an": "back",
            "answer": "back",
        }
        normalized_cols = {col: rename_map.get(col.strip().lower(), col.strip().lower()) for col in df.columns}
        df = df.rename(columns=normalized_cols)

        if "front" not in df.columns or "back" not in df.columns:
            raise ValueError("File CSV cần có ít nhất cột 'front' (Mặt trước) và 'back' (Mặt sau).")

        if "deck_name" not in df.columns:
            df["deck_name"] = os.path.splitext(os.path.basename(file_path))[0]
        if "subject" not in df.columns:
            df["subject"] = ""
        if "topic" not in df.columns:
            df["topic"] = ""

        added_cards = 0
        skipped_duplicates = 0
        created_decks = 0

        existing_decks = {d["name"]: d["id"] for d in self.get_decks()}

        for _, row in df.iterrows():
            deck_name = str(row["deck_name"]).strip() or "Bộ thẻ nhập từ CSV"
            subject = str(row["subject"]).strip()
            topic = str(row["topic"]).strip()
            front = str(row["front"]).strip()
            back = str(row["back"]).strip()
            if not front or not back:
                continue

            if deck_name not in existing_decks:
                deck_id = self._get_or_create_deck(deck_name, subject, topic)
                existing_decks[deck_name] = deck_id
                created_decks += 1
            else:
                deck_id = existing_decks[deck_name]

            with self._connect() as conn:
                dup = conn.execute(
                    "SELECT id FROM cards WHERE deck_id = ? AND front = ? AND back = ?",
                    (deck_id, front, back),
                ).fetchone()
            if dup:
                skipped_duplicates += 1
                continue

            self.create_card(deck_id, front, back)
            added_cards += 1

        return {
            "created_decks": created_decks,
            "added_cards": added_cards,
            "skipped_duplicates": skipped_duplicates,
        }

    def export_csv(self, file_path: str, deck_id: int | None = None) -> int:
        """Export bộ thẻ và các thẻ ra file CSV bằng Pandas."""
        sql = """
            SELECT
                d.name AS deck_name,
                d.subject AS subject,
                d.topic AS topic,
                c.front AS front,
                c.back AS back,
                c.mastery_status AS mastery_status,
                c.review_count AS review_count
            FROM cards c
            JOIN decks d ON c.deck_id = d.id
        """
        params: list[Any] = []
        if deck_id is not None:
            sql += " WHERE d.id = ?"
            params.append(deck_id)
        sql += " ORDER BY d.id ASC, c.id ASC"

        with self._connect() as conn:
            df = pd.read_sql_query(sql, conn, params=params)

        df.to_csv(file_path, index=False, encoding="utf-8-sig")
        return len(df)

    # ------------------------------------------------------------------
    # Thuật toán FSRS & Điểm ưu tiên NumPy
    # ------------------------------------------------------------------
    def _row_to_fsrs_card(self, row: dict[str, Any]) -> fsrs.Card:
        return fsrs.Card(
            card_id=int(row["id"]),
            state=fsrs.State(int(row["fsrs_state"])),
            step=row["fsrs_step"],
            stability=row["fsrs_stability"],
            difficulty=row["fsrs_difficulty"],
            due=from_iso_utc(row["fsrs_due"]),
            last_review=from_iso_utc(row["fsrs_last_review"]),
        )

    def compute_priority_scores(self, cards: list[dict[str, Any]], now: datetime | None = None) -> np.ndarray:
        """
        Dùng NumPy tính điểm ưu tiên (0..1+) cho danh sách thẻ.
        Thẻ quá hạn lâu, khả năng nhớ (retrievability) thấp, độ khó cao hoặc từng 'Chưa nhớ'
        sẽ có điểm ưu tiên cao hơn và xuất hiện trước.
        """
        if not cards:
            return np.array([], dtype=np.float64)

        ref_now = now or utc_now()
        n = len(cards)

        overdue_hours = np.zeros(n, dtype=np.float64)
        retrievability = np.zeros(n, dtype=np.float64)
        difficulty_norm = np.zeros(n, dtype=np.float64)
        forgot_mask = np.zeros(n, dtype=np.float64)
        new_mask = np.zeros(n, dtype=np.float64)

        for idx, row in enumerate(cards):
            due_dt = from_iso_utc(row["fsrs_due"]) or ref_now
            overdue_hours[idx] = (ref_now - due_dt).total_seconds() / 3600.0

            if row["fsrs_last_review"] and row["fsrs_stability"]:
                fsrs_card = self._row_to_fsrs_card(row)
                retrievability[idx] = float(self.scheduler.get_card_retrievability(fsrs_card, ref_now))
            else:
                retrievability[idx] = 0.55

            diff = row["fsrs_difficulty"]
            difficulty_norm[idx] = (float(diff) / 10.0) if diff is not None else 0.5
            forgot_mask[idx] = 1.0 if row["mastery_status"] == "forgot" else 0.0
            new_mask[idx] = 1.0 if int(row["review_count"]) == 0 else 0.0

        # Chuẩn hóa thời gian quá hạn bằng hàm tanh / log để tránh giá trị cực đoan
        overdue_pos = np.maximum(overdue_hours, 0.0)
        overdue_factor = np.tanh(np.log1p(overdue_pos) / 4.0)
        # Phạt nhẹ thẻ chưa đến hạn để chúng xếp sau thẻ đến hạn
        not_due_penalty = np.where(overdue_hours < 0.0, np.tanh(np.abs(overdue_hours) / 24.0) * 0.35, 0.0)

        scores = (
            0.40 * overdue_factor
            + 0.30 * (1.0 - retrievability)
            + 0.15 * np.clip(difficulty_norm, 0.0, 1.0)
            + 0.15 * forgot_mask
            + 0.05 * new_mask
            - not_due_penalty
        )
        return np.round(scores, 4)

    def get_study_queue(
        self,
        deck_id: int | None = None,
        due_only: bool = True,
    ) -> list[dict[str, Any]]:
        """Trả về hàng đợi thẻ học tập đã sắp xếp theo điểm ưu tiên NumPy."""
        now = utc_now()
        now_iso = to_iso_utc(now)

        sql = """
            SELECT c.*, d.name AS deck_name, d.subject AS deck_subject, d.topic AS deck_topic
            FROM cards c
            JOIN decks d ON c.deck_id = d.id
        """
        conditions: list[str] = []
        params: list[Any] = []
        if deck_id is not None:
            conditions.append("c.deck_id = ?")
            params.append(deck_id)
        if due_only:
            conditions.append("(c.fsrs_due <= ? OR c.mastery_status IN ('new', 'forgot'))")
            params.append(now_iso)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        with self._connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

        if not rows:
            return []

        scores = self.compute_priority_scores(rows, now=now)
        order = np.argsort(-scores, kind="stable")

        ordered_cards: list[dict[str, Any]] = []
        for idx in order:
            card = rows[int(idx)]
            card["priority_score"] = float(scores[int(idx)])
            if card["fsrs_last_review"] and card["fsrs_stability"]:
                fsrs_card = self._row_to_fsrs_card(card)
                card["retrievability"] = round(
                    float(self.scheduler.get_card_retrievability(fsrs_card, now)) * 100.0, 1
                )
            else:
                card["retrievability"] = None
            ordered_cards.append(card)
        return ordered_cards

    def preview_next_intervals(self, card_row: dict[str, Any]) -> dict[int, str]:
        """Dự đoán khoảng thời gian lặp lại cho 3 mức đánh giá (Chưa nhớ / Cần ôn lại / Đã thuộc)."""
        now = utc_now()
        base_card = self._row_to_fsrs_card(card_row)
        previews: dict[int, str] = {}
        for rating_code, fsrs_rating in FSRS_RATING_MAP.items():
            # Tạo bản sao để preview không làm biến đổi state
            copy_card = fsrs.Card.from_dict(base_card.to_dict())
            updated_card, _ = self.scheduler.review_card(copy_card, fsrs_rating, review_datetime=now)
            previews[rating_code] = format_interval_vi(updated_card.due, now)
        return previews

    def review_card(self, card_id: int, rating_code: int) -> dict[str, Any]:
        """Cập nhật trạng thái FSRS của thẻ và ghi lịch sử học tập vào SQLite."""
        if rating_code not in FSRS_RATING_MAP:
            raise ValueError("Mức đánh giá không hợp lệ.")

        row = self.get_card_by_id(card_id)
        if not row:
            raise ValueError("Không tìm thấy thẻ cần đánh giá.")

        now = utc_now()
        fsrs_card = self._row_to_fsrs_card(row)
        before_priority = float(self.compute_priority_scores([row], now=now)[0])
        retrievability = (
            float(self.scheduler.get_card_retrievability(fsrs_card, now))
            if row["fsrs_last_review"] and row["fsrs_stability"]
            else 0.5
        )

        updated_card, _ = self.scheduler.review_card(
            fsrs_card,
            FSRS_RATING_MAP[rating_code],
            review_datetime=now,
        )

        mastery_status = MASTERY_STATUS_MAP[rating_code]
        next_due_iso = to_iso_utc(updated_card.due)
        now_iso = to_iso_utc(now)

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE cards
                SET fsrs_state = ?,
                    fsrs_step = ?,
                    fsrs_stability = ?,
                    fsrs_difficulty = ?,
                    fsrs_due = ?,
                    fsrs_last_review = ?,
                    mastery_status = ?,
                    review_count = review_count + 1,
                    last_rating = ?
                WHERE id = ?
                """,
                (
                    int(updated_card.state.value),
                    updated_card.step,
                    updated_card.stability,
                    updated_card.difficulty,
                    next_due_iso,
                    to_iso_utc(updated_card.last_review),
                    mastery_status,
                    rating_code,
                    card_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO review_history (
                    card_id, deck_id, rating, rating_label,
                    reviewed_at, retrievability, priority_score, next_due
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card_id,
                    row["deck_id"],
                    rating_code,
                    RATING_LABELS[rating_code],
                    now_iso,
                    round(retrievability, 4),
                    before_priority,
                    next_due_iso,
                ),
            )

        return {
            "card_id": card_id,
            "mastery_status": mastery_status,
            "next_due": next_due_iso,
            "interval_text": format_interval_vi(updated_card.due, now),
        }

    # ------------------------------------------------------------------
    # Thống kê & Phân tích dữ liệu bằng Pandas
    # ------------------------------------------------------------------
    def get_statistics(self, days: int = 7, weeks: int = 4) -> dict[str, Any]:
        """Đọc dữ liệu SQLite qua Pandas DataFrame để tính toán thống kê học tập."""
        now = utc_now()
        now_iso = to_iso_utc(now)

        with self._connect() as conn:
            decks_df = pd.read_sql_query("SELECT * FROM decks", conn)
            cards_df = pd.read_sql_query("SELECT * FROM cards", conn)
            history_df = pd.read_sql_query("SELECT * FROM review_history", conn)

        total_decks = int(len(decks_df))
        total_cards = int(len(cards_df))

        if total_cards > 0:
            status_counts = cards_df["mastery_status"].value_counts().to_dict()
            mastered = int(status_counts.get("mastered", 0))
            review = int(status_counts.get("review", 0))
            forgot = int(status_counts.get("forgot", 0))
            new_cards = int(status_counts.get("new", 0))
            due_today = int((cards_df["fsrs_due"] <= now_iso).sum())
        else:
            mastered = review = forgot = new_cards = due_today = 0

        not_mastered = total_cards - mastered
        mastery_rate = round((mastered / total_cards) * 100.0, 1) if total_cards > 0 else 0.0

        # Tính chuỗi ngày học liên tiếp (streak) & tiến độ theo ngày / tuần
        local_tz = datetime.now().astimezone().tzinfo
        today_local = datetime.now(local_tz).date()

        date_index = pd.date_range(end=today_local, periods=days, freq="D").date
        daily_df = pd.DataFrame(
            {
                "date": date_index,
                "label": [d.strftime("%d/%m") for d in date_index],
                "forgot": 0,
                "review": 0,
                "mastered": 0,
                "total": 0,
            }
        )

        # Tạo khung tuần gần nhất
        current_week_start = today_local - timedelta(days=today_local.weekday())
        week_starts = [current_week_start - timedelta(weeks=w) for w in range(weeks - 1, -1, -1)]
        weekly_df = pd.DataFrame(
            {
                "week_start": week_starts,
                "label": [f"T{ws.isocalendar().week}\n({ws.strftime('%d/%m')})" for ws in week_starts],
                "forgot": 0,
                "review": 0,
                "mastered": 0,
                "total": 0,
            }
        )

        total_reviews = int(len(history_df))
        today_reviews = 0
        streak_days = 0

        if not history_df.empty:
            parsed_ts = pd.to_datetime(history_df["reviewed_at"], utc=True).dt.tz_convert(local_tz)
            history_df = history_df.copy()
            history_df["local_date"] = parsed_ts.dt.date
            history_df["week_start"] = history_df["local_date"].apply(
                lambda d: d - timedelta(days=d.weekday())
            )

            today_reviews = int((history_df["local_date"] == today_local).sum())

            # Tính streak
            studied_dates = set(history_df["local_date"].tolist())
            cursor_date = today_local if today_local in studied_dates else today_local - timedelta(days=1)
            while cursor_date in studied_dates:
                streak_days += 1
                cursor_date -= timedelta(days=1)

            # Tổng hợp theo ngày bằng Pandas pivot_table / groupby
            daily_grouped = (
                history_df.groupby(["local_date", "rating"]).size().unstack(fill_value=0)
            )
            for idx, row in daily_df.iterrows():
                d = row["date"]
                if d in daily_grouped.index:
                    f_cnt = int(daily_grouped.loc[d].get(RATING_FORGOT, 0))
                    r_cnt = int(daily_grouped.loc[d].get(RATING_REVIEW, 0))
                    m_cnt = int(daily_grouped.loc[d].get(RATING_MASTERED, 0))
                    daily_df.at[idx, "forgot"] = f_cnt
                    daily_df.at[idx, "review"] = r_cnt
                    daily_df.at[idx, "mastered"] = m_cnt
                    daily_df.at[idx, "total"] = f_cnt + r_cnt + m_cnt

            # Tổng hợp theo tuần bằng Pandas
            weekly_grouped = (
                history_df.groupby(["week_start", "rating"]).size().unstack(fill_value=0)
            )
            for idx, row in weekly_df.iterrows():
                ws = row["week_start"]
                if ws in weekly_grouped.index:
                    f_cnt = int(weekly_grouped.loc[ws].get(RATING_FORGOT, 0))
                    r_cnt = int(weekly_grouped.loc[ws].get(RATING_REVIEW, 0))
                    m_cnt = int(weekly_grouped.loc[ws].get(RATING_MASTERED, 0))
                    weekly_df.at[idx, "forgot"] = f_cnt
                    weekly_df.at[idx, "review"] = r_cnt
                    weekly_df.at[idx, "mastered"] = m_cnt
                    weekly_df.at[idx, "total"] = f_cnt + r_cnt + m_cnt

        # Tổng hợp mức độ ghi nhớ theo bộ thẻ bằng Pandas
        deck_summary: list[dict[str, Any]] = []
        if not decks_df.empty:
            if cards_df.empty:
                for _, drow in decks_df.iterrows():
                    deck_summary.append(
                        {
                            "deck_name": drow["name"],
                            "subject": drow["subject"],
                            "total": 0,
                            "mastered": 0,
                            "not_mastered": 0,
                            "mastery_rate": 0.0,
                        }
                    )
            else:
                merged = decks_df.merge(
                    cards_df, left_on="id", right_on="deck_id", how="left", suffixes=("", "_card")
                )
                for _, group in merged.groupby("id", sort=False):
                    dname = str(group["name"].iloc[0])
                    subj = str(group["subject"].iloc[0])
                    valid_cards = group.dropna(subset=["id_card"])
                    t = int(len(valid_cards))
                    m = int((valid_cards["mastery_status"] == "mastered").sum()) if t else 0
                    deck_summary.append(
                        {
                            "deck_name": dname,
                            "subject": subj,
                            "total": t,
                            "mastered": m,
                            "not_mastered": t - m,
                            "mastery_rate": round((m / t) * 100.0, 1) if t else 0.0,
                        }
                    )

        return {
            "total_decks": total_decks,
            "total_cards": total_cards,
            "mastered_cards": mastered,
            "review_cards": review,
            "forgot_cards": forgot,
            "new_cards": new_cards,
            "not_mastered_cards": not_mastered,
            "due_today": due_today,
            "mastery_rate": mastery_rate,
            "total_reviews": total_reviews,
            "today_reviews": today_reviews,
            "streak_days": streak_days,
            "daily_df": daily_df,
            "weekly_df": weekly_df,
            "deck_summary": deck_summary,
        }
