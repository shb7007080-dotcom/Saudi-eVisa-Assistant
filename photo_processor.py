from PIL import Image, ImageOps
from pathlib import Path
import io


def prepare_photo(cropped_image, output_path):
    image = cropped_image.convert("RGB")

    image = ImageOps.pad(
        image,
        (200, 200),
        method=Image.Resampling.LANCZOS,
        color="white",
        centering=(0.5, 0.5)
    )

    for quality in range(95, 19, -5):
        buffer = io.BytesIO()

        image.save(
            buffer,
            format="JPEG",
            quality=quality,
            optimize=True
        )

        size_kb = len(buffer.getvalue()) / 1024

        if 5 <= size_kb <= 100:
            output = Path(output_path)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(buffer.getvalue())

            return {
                "success": True,
                "width": 200,
                "height": 200,
                "size_kb": round(size_kb, 2),
                "path": str(output)
            }

    raise ValueError("Surat hajmini 5–100 KB oralig'iga moslab bo'lmadi")
