import unittest

from plate_text import Voter, format_plate, is_valid, normalize


class TestPlateText(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize("51F-123.45"), "51F12345")
        self.assertEqual(normalize("5lF-l23.45"), "51F12345")
        self.assertEqual(normalize("3OA-999.99"), "30A99999")
        self.assertEqual(normalize("51 0-123.45"), "51D12345")
        self.assertEqual(normalize("29LD-123.45"), "29LD12345")
        # lỗi EasyOCR đo thật trên ảnh biển 29A-000.03 và 15A-000.01 (2026-11-25)
        self.assertEqual(normalize("294-000.03"), "29A00003")
        self.assertEqual(normalize("T5AUUUU1"), "15A00001")
        # seri 2 chữ: EasyOCR đọc đúng B/G nhưng bản cũ đổi thành 8/6 (ảnh chụp camera thật 2026-11-26)
        self.assertEqual(normalize("50-AB 029.29"), "50AB02929")
        self.assertEqual(normalize("50-AG 024.68"), "50AG02468")
        # ký tự 4 đọc nhầm số thành chữ: 2 chữ + 4 số không có thật nên vẫn đổi về số
        self.assertEqual(normalize("29-XG 2566"), "29X62566")
        self.assertEqual(normalize(""), "")
        self.assertEqual(normalize("|||"), "")

    def test_is_valid(self):
        for p in ("51F12345", "30A9999", "59X112345", "29LD12345"):
            self.assertTrue(is_valid(p), p)
        self.assertTrue(is_valid("50AB02929"))
        for p in ("ABC", "", "5112345", "51F123", "51FL2345"):  # 51FL2345: seri 2 chữ phải có 5 số
            self.assertFalse(is_valid(p), p)

    def test_format_plate(self):
        self.assertEqual(format_plate("51F12345"), "51F-123.45")
        self.assertEqual(format_plate("30A9999"), "30A-9999")
        self.assertEqual(format_plate("59X112345"), "59X1-123.45")
        self.assertEqual(format_plate("29LD12345"), "29LD-123.45")

    def test_is_valid_two_rows_checks_bottom_row(self):
        self.assertTrue(is_valid("51G65655", top_len=3))
        self.assertTrue(is_valid("29X62566", top_len=4))
        self.assertFalse(is_valid("51G656551", top_len=3))  # dòng dưới 6 số: không có biển nào như vậy
        self.assertFalse(is_valid("51G656", top_len=3))     # dòng dưới 3 số
        self.assertFalse(is_valid("5166565", top_len=3))    # dòng trên không có chữ seri

    def test_format_plate_two_rows_uses_top_row_length(self):
        # biển xe máy 2 dòng 29X6 / 2566: chuỗi 8 ký tự giống biển ô tô, phải dựa vào dòng trên
        self.assertEqual(format_plate("29X62566", top_len=4), "29X6-2566")
        self.assertEqual(format_plate("59X112345", top_len=4), "59X1-123.45")
        self.assertEqual(format_plate("51F12345", top_len=3), "51F-123.45")  # ô tô biển vuông 51F / 123.45
        self.assertEqual(format_plate("29X62566", top_len=6), "29X-625.66")  # dòng trên đọc lạ: quay về cách cũ

    def test_voter(self):
        v = Voter(3)
        self.assertIsNone(v.add(1, "51F12345"))
        self.assertIsNone(v.add(1, "51F12845"))
        self.assertIsNone(v.add(1, "51F12345"))
        self.assertEqual(v.add(1, "51F12345"), "51F12345")
        self.assertIsNone(v.add(1, "51F12345"))  # đã chốt, không trả lại
        self.assertEqual(v.confirmed(1), "51F12345")
        v.forget(1)
        self.assertIsNone(v.confirmed(1))



if __name__ == "__main__":
    unittest.main()
