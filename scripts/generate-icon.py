from pathlib import Path

from PIL import Image, ImageDraw


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    output = root / "src" / "calibration_handoff" / "resources" / "app.ico"
    output.parent.mkdir(parents=True, exist_ok=True)

    size = 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (12, 12, 244, 244),
        radius=58,
        fill="#216b5d",
    )
    draw.rounded_rectangle(
        (58, 58, 198, 198),
        radius=20,
        outline="#ffffff",
        width=10,
    )
    draw.line((82, 96, 174, 96), fill="#ffffff", width=10)
    draw.line((82, 128, 150, 128), fill="#ffffff", width=10)
    draw.line((82, 160, 126, 160), fill="#ffffff", width=10)
    image.save(output, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


if __name__ == "__main__":
    main()
