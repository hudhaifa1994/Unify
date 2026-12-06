"""
Technical brand asset derivation script for AL AKKAD - ACCOUNTING SYSTEM.

STRICT BRANDING POLICY:
- Uses ONLY the untouched official logo (`assets/branding/logo_original.png`).
- NEVER redraws, crops, recolors, stretches, or modifies any visual element.
- Only scales proportionally and adds safe padding where required by OS icon specs.
"""
import json
import os
import shutil
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC_LOGO = ROOT / "assets" / "branding" / "logo_original.png"
BRAND_DIR = ROOT / "assets" / "branding"

# Official deep navy from Section 4.2 used ONLY as safe-area background where OS requires opaque icons (e.g. iOS App Store)
DEEP_NAVY_RGB = (7, 29, 73)


def make_transparent_resize(img: Image.Image, size: int) -> Image.Image:
    return img.resize((size, size), Image.Resampling.LANCZOS)


def make_padded_opaque_icon(img: Image.Image, size: int, pad_ratio: float = 0.08) -> Image.Image:
    canvas = Image.new("RGB", (size, size), DEEP_NAVY_RGB)
    inner_size = int(round(size * (1.0 - 2 * pad_ratio)))
    resized = img.resize((inner_size, inner_size), Image.Resampling.LANCZOS)
    offset = (size - inner_size) // 2
    canvas.paste(resized, (offset, offset), resized)
    return canvas


def make_padded_transparent_icon(img: Image.Image, size: int, pad_ratio: float = 0.06) -> Image.Image:
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner_size = int(round(size * (1.0 - 2 * pad_ratio)))
    resized = img.resize((inner_size, inner_size), Image.Resampling.LANCZOS)
    offset = (size - inner_size) // 2
    canvas.paste(resized, (offset, offset), resized)
    return canvas


def main() -> None:
    if not SRC_LOGO.exists():
        raise FileNotFoundError(f"Official logo missing: {SRC_LOGO}")

    img = Image.open(SRC_LOGO).convert("RGBA")
    assert img.size[0] == img.size[1], f"Expected square official logo, got {img.size}"

    # 1. Standard derived transparent PNGs & WebP
    derivatives = {
        "logo_splash_1024.png": 1024,
        "logo_login_512.png": 512,
        "logo_report_256.png": 256,
        "logo_header_128.png": 128,
        "logo_favicon_64.png": 64,
    }
    for fname, sz in derivatives.items():
        make_transparent_resize(img, sz).save(BRAND_DIR / fname, format="PNG", optimize=True)

    make_transparent_resize(img, 512).save(BRAND_DIR / "logo.webp", format="WEBP", quality=92, method=6)

    # 2. Padded opaque square icon (1024x1024) for app stores / iOS
    make_padded_opaque_icon(img, 1024, pad_ratio=0.07).save(
        BRAND_DIR / "logo_icon_1024_padded.png", format="PNG", optimize=True
    )

    # 3. Windows multi-resolution .ico (preserving transparency & safe padding)
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    ico_base = make_padded_transparent_icon(img, 256, pad_ratio=0.04)
    ico_base.save(BRAND_DIR / "windows_app_icon.ico", format="ICO", sizes=ico_sizes)

    # 4. Android mipmap icons + Play Store 512x512 icon
    android_mipmaps = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    for folder, sz in android_mipmaps.items():
        out_dir = BRAND_DIR / "android" / folder
        out_dir.mkdir(parents=True, exist_ok=True)
        make_padded_opaque_icon(img, sz, pad_ratio=0.08).save(
            out_dir / "ic_launcher.png", format="PNG", optimize=True
        )
        make_padded_transparent_icon(img, sz, pad_ratio=0.14).save(
            out_dir / "ic_launcher_foreground.png", format="PNG", optimize=True
        )
    make_padded_opaque_icon(img, 512, pad_ratio=0.07).save(
        BRAND_DIR / "android" / "playstore_icon_512.png", format="PNG", optimize=True
    )

    # 5. iOS AppIcon.appiconset (opaque RGB PNGs per Apple HIG)
    ios_specs = [
        ("Icon-App-20x20@2x.png", 40, "20x20", "2x", "iphone"),
        ("Icon-App-20x20@3x.png", 60, "20x20", "3x", "iphone"),
        ("Icon-App-29x29@2x.png", 58, "29x29", "2x", "iphone"),
        ("Icon-App-29x29@3x.png", 87, "29x29", "3x", "iphone"),
        ("Icon-App-40x40@2x.png", 80, "40x40", "2x", "iphone"),
        ("Icon-App-40x40@3x.png", 120, "40x40", "3x", "iphone"),
        ("Icon-App-60x60@2x.png", 120, "60x60", "2x", "iphone"),
        ("Icon-App-60x60@3x.png", 180, "60x60", "3x", "iphone"),
        ("Icon-App-76x76@2x.png", 152, "76x76", "2x", "ipad"),
        ("Icon-App-83.5x83.5@2x.png", 167, "83.5x83.5", "2x", "ipad"),
        ("Icon-App-1024x1024@1x.png", 1024, "1024x1024", "1x", "ios-marketing"),
    ]
    ios_dir = BRAND_DIR / "ios" / "AppIcon.appiconset"
    ios_dir.mkdir(parents=True, exist_ok=True)
    ios_images = []
    for fname, px, pt, scale, idiom in ios_specs:
        make_padded_opaque_icon(img, px, pad_ratio=0.07).save(ios_dir / fname, format="PNG", optimize=True)
        ios_images.append({"filename": fname, "idiom": idiom, "scale": scale, "size": pt})
    with open(ios_dir / "Contents.json", "w", encoding="utf-8") as f:
        json.dump({"images": ios_images, "info": {"author": "al-akkad-build", "version": 1}}, f, indent=2)

    # 6. Copy Arabic fonts for PDF reports
    fonts_dir = ROOT / "assets" / "fonts"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    for font_name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"):
        src_font = Path("/usr/share/fonts/truetype/dejavu") / font_name
        if src_font.exists():
            shutil.copy2(src_font, fonts_dir / font_name)

    print("Brand assets successfully derived from untouched official logo.")


if __name__ == "__main__":
    main()
