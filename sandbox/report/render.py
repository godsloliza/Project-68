"""แปลงรายงาน HTML เป็น PDF อ่านจากไฟล์ที่ worker ส่งเข้ามาเท่านั้น และโหลดได้เฉพาะฟอนต์ใน image นี้"""
from pathlib import Path

from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration
from weasyprint.urls import URLFetcher

HERE = Path("/opt/oj")
FONTS = [(HERE / f"sarabun-{part}-{weight}-normal.woff2").as_uri()
         for part in ("thai", "latin") for weight in (400, 700)]


class OnlyFonts(URLFetcher):
    def fetch(self, url, headers=None):
        if url not in FONTS:
            raise ValueError("blocked")
        return super().fetch(url, headers)


fonts, fetcher = FontConfiguration(), OnlyFonts()
style = CSS(filename=HERE / "report.css", url_fetcher=fetcher, font_config=fonts)
HTML(filename="/work/report.html", encoding="utf-8", url_fetcher=fetcher).write_pdf(
    "/work/report.pdf", stylesheets=[style], font_config=fonts)
