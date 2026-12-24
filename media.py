"""Validation for inline report media. No external files or URLs are loaded."""
import base64, binascii, re
from io import BytesIO
from PIL import Image

MAX_REPORT_HTML = 12_000_000
MAX_IMAGE_BYTES = 750_000
MAX_IMAGES = 10
MAX_ROWS = 40
MAX_COLS = 8
MAX_CAPTION = 500

def image_bytes(src):
    match = re.fullmatch(r"data:image/(png|jpeg);base64,([A-Za-z0-9+/=]+)", src or "")
    if not match or len(match[2]) > (MAX_IMAGE_BYTES * 4 // 3 + 4):
        raise ValueError("Figures must be PNG or JPEG images under 750 KB after resizing.")
    try:
        raw=base64.b64decode(match[2], validate=True)
        if len(raw)>MAX_IMAGE_BYTES: raise ValueError()
        with Image.open(BytesIO(raw)) as im:
            if im.format != {"png":"PNG","jpeg":"JPEG"}[match[1]] or im.width>1600 or im.height>1600 or im.width*im.height>2_560_000:
                raise ValueError()
            im.verify()
        return raw
    except (ValueError, OSError, binascii.Error, Image.DecompressionBombError):
        raise ValueError("Figure image is invalid or too large. Reinsert a PNG or JPEG.")

def media_items(soup):
    return soup.find_all("figure")

def validate_sections(soups, final=False):
    figures=tables=0
    for soup in soups:
        for fig in media_items(soup):
            if fig.find_parent("figure"): raise ValueError("Figures and tables cannot be nested.")
            images=fig.find_all("img"); tbl=fig.find_all("table")
            if len(images)+len(tbl)!=1: raise ValueError("Each figure block needs one image or one table.")
            caps=fig.find_all("figcaption")
            if len(caps)!=1: raise ValueError("Each figure or table must have one caption field.")
            caption=caps[0].get_text(" ",strip=True)
            if len(caption)>MAX_CAPTION: raise ValueError("Keep captions to 500 characters or fewer.")
            if final and not caption: raise ValueError("Enter a caption for every figure and table before submitting.")
            if images:
                figures+=1; image_bytes(images[0].get("src"))
            else:
                tables+=1; table=tbl[0]
                rows=table.find_all("tr")
                if not 1<=len(rows)<=MAX_ROWS: raise ValueError("Tables can contain up to 40 rows, including the header.")
                widths=[len(row.find_all(["td","th"],recursive=False)) for row in rows]
                if not widths or len(set(widths))!=1 or not 1<=widths[0]<=MAX_COLS:
                    raise ValueError("Tables must have 1–8 columns and matching row widths.")
                if any(len(cell.get_text())>1000 for cell in table.find_all(["td","th"])):
                    raise ValueError("Keep each table cell to 1,000 characters or fewer.")
        # Disallow unwrapped media, including malicious nested content.
        if any(not x.find_parent("figure") for x in soup.find_all(["table","img","figcaption"])):
            raise ValueError("Use the Insert Figure or Insert Table controls for media.")
    if figures>MAX_IMAGES: raise ValueError("A report may contain up to 10 figures.")
    if tables>20: raise ValueError("A report may contain up to 20 tables.")
