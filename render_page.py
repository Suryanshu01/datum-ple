"""Executed in the task container only. Page numbers are one-based."""
import io
import json
import shutil
import subprocess
import sys

path, page, region, out = sys.argv[1:]
x0, y0, x1, y1 = json.loads(region)
if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
    raise ValueError("use [left, top, right, bottom] fractions between 0 and 1")
page = int(page)
if page < 1:
    raise ValueError("first page = 1")
data = None
if path.lower().endswith(".pdf"):
    try:
        import fitz
    except ImportError:
        if not shutil.which("pdftoppm"):
            raise RuntimeError("No PyMuPDF or pdftoppm. Try image extraction in shell.")
        data = subprocess.check_output(["pdftoppm", "-png", "-f", str(page), "-l", str(page),
                                        "-singlefile", "-scale-to", "3600", path])
    else:
        with fitz.open(path) as doc:
            p = doc[page-1]
            w,h = p.rect.width,p.rect.height
            clip = fitz.Rect(x0*w, y0*h, x1*w, y1*h)
            scale = min(11., 2100/max(clip.width,clip.height))
            img = p.get_pixmap(matrix=fitz.Matrix(scale,scale), clip=clip, alpha=False)
            img.save(out)
            print("page", page, "of", len(doc), "pixels", img.width, img.height)
            sys.exit()
try:
    from PIL import Image
except ImportError:
    if data and (x0,y0,x1,y1)==(0,0,1,1):
        with open(out,"wb") as f:
            f.write(data)
        sys.exit()
    raise
with Image.open(io.BytesIO(data) if data else path) as image:
    w,h = image.size
    image = image.crop((int(w*x0),int(h*y0),int(w*x1),int(h*y1)))
    image.thumbnail((2100,2100))
    image.convert("RGB").save(out,format="PNG")
    print("pixels",*image.size)
