"""
main.py - Điểm khởi chạy chính của ứng dụng Flashcard & Theo dõi tiến độ học tập.
Bài tập lớn môn Lập trình Python - Nhóm 5 - Lớp Sư phạm Tin K1.
"""

from controller import FlashcardController
from model import FlashcardModel
from view import FlashcardView


def main() -> None:
    model = FlashcardModel()
    view = FlashcardView()
    controller = FlashcardController(model, view)
    controller.start()
    view.mainloop()


if __name__ == "__main__":
    main()
