import fitz
import pytesseract
from PIL import Image
from io import BytesIO

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

pdf = fitz.open("test.png")

for page in pdf:
    pix = page.get_pixmap(dpi=200)
    image = Image.open(BytesIO(pix.tobytes("png")))

    texte = pytesseract.image_to_string(image, lang="fra+eng")

    print(texte)