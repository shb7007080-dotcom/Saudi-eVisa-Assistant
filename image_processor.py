from PIL import Image, ImageOps, ImageEnhance
from pathlib import Path


def process_passport_image(input_path, output_path):
    image = Image.open(input_path)

    # Telefon kamerasi yo'nalishini to'g'rilash
    image = ImageOps.exif_transpose(image)

    # Juda katta rasmlarni kichraytirish
    image.thumbnail((2500, 2500), Image.Resampling.LANCZOS)

    # Kontrastni yaxshilash
    image = ImageOps.grayscale(image)
    image = ImageEnhance.Contrast(image).enhance(1.5)

    # Natijani saqlash
    image.save(
        output_path,
        format="JPEG",
        quality=90,
        optimize=True
    )

    return {
        "success": True,
        "output": str(output_path),
        "width": image.width,
        "height": image.height
    }
