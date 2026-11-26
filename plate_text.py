"""Chuẩn hóa, kiểm tra định dạng và bỏ phiếu cho chữ biển số VN. Không có I/O."""
import re
from collections import Counter

from config import PLATE_REGEX, VOTES_TO_CONFIRM

# OCR hay nhầm chữ và số giống hình nhau; sửa theo vị trí phải là số hay chữ.
TO_DIGIT = str.maketrans("OIQLZSBGDTU", "01112586010")
TO_LETTER = str.maketrans("085264", "DBSZGA")


def normalize(raw: str) -> str:
    s = re.sub(r"[^0-9A-Z]", "", raw.upper())
    if len(s) < 3:
        return s
    head = s[:2].translate(TO_DIGIT) + s[2].translate(TO_LETTER)
    rest = s[3:]
    as_digits = head + rest.translate(TO_DIGIT)
    # ký tự 4 là chữ: giữ đúng chữ EasyOCR đọc (seri 2 chữ 50AB, 29LD...) nếu ra biển hợp lệ, tức có đủ 5 số;
    # không hợp lệ (vd. 51FL2345, 29XG2566) thì đó là số bị đọc nhầm thành chữ. O/I/Q không có trong seri VN.
    if rest and rest[0].isalpha() and rest[0] not in "OIQ":
        as_series = head + rest[0] + rest[1:].translate(TO_DIGIT)
        if is_valid(as_series):
            return as_series
    return as_digits


def is_valid(plate: str, top_len: int | None = None) -> bool:
    """Đúng định dạng biển VN. Biển 2 dòng (biết top_len) còn phải có dòng trên là seri, dòng dưới 4–5 số."""
    if re.fullmatch(PLATE_REGEX, plate) is None:
        return False
    if top_len is None:
        return True
    return (re.fullmatch(r"\d{2}[A-Z][A-Z0-9]?", plate[:top_len]) is not None
            and re.fullmatch(r"\d{4,5}", plate[top_len:]) is not None)


def format_plate(plate: str, top_len: int | None = None) -> str:
    """51F12345 -> 51F-123.45, 59X112345 -> 59X1-123.45. Chuỗi không hợp lệ trả nguyên.

    top_len: số ký tự dòng trên của biển 2 dòng. Cần vì 8 ký tự vừa có thể là ô tô 51F-123.45
    vừa có thể là xe máy 29X6-2566; chỉ dòng trên mới phân biệt được.
    """
    m = re.fullmatch(r"(\d{2}[A-Z]{1,2})(\d+)", plate)
    if not m or not is_valid(plate):
        return plate
    series, digits = m.groups()
    if top_len in (3, 4) and top_len >= len(series):  # dòng trên = seri (51F, 29X6, 29LD)
        series, digits = plate[:top_len], plate[top_len:]
    elif len(digits) == 6:  # seri có thêm 1 số (xe máy): 59X1 + 12345
        series, digits = series + digits[0], digits[1:]
    if len(digits) == 5:
        digits = f"{digits[:3]}.{digits[3:]}"
    return f"{series}-{digits}"


class Voter:
    """Mỗi track bỏ phiếu qua nhiều khung hình; chốt khi một chuỗi đủ số phiếu.

    Đã thử bỏ phiếu theo từng ký tự (2026-11-26): không chốt đúng hơn, vì EasyOCR thường sai lặp lại
    đúng một chỗ (Y->7, 0->1) chứ không rải rác, nên giữ cách đơn giản này.
    """

    def __init__(self, votes_to_confirm: int = VOTES_TO_CONFIRM):
        self.need = votes_to_confirm
        self.votes: dict[int, Counter] = {}
        self.done: dict[int, str] = {}

    def add(self, track_id: int, plate: str) -> str | None:
        if track_id in self.done:
            return None
        c = self.votes.setdefault(track_id, Counter())
        c[plate] += 1
        if c[plate] >= self.need:
            self.done[track_id] = plate
            del self.votes[track_id]
            return plate
        return None

    def confirmed(self, track_id: int) -> str | None:
        return self.done.get(track_id)

    def forget(self, track_id: int) -> None:
        self.votes.pop(track_id, None)
        self.done.pop(track_id, None)
