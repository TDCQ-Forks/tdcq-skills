"""把本期关键帧拼成一张总览图 output/keyframes_overview.jpg。用法：python make_overview.py [本期文件夹]"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def contact_sheet(items, out_path, find_font, cols=2, tw=640, th=360, pad=16, hdr=34):
    """items: [(标题, 图片路径)]"""
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + hdr) + (rows + 1) * pad), (18, 22, 36))
    draw = ImageDraw.Draw(sheet)
    fp = find_font()
    font = ImageFont.truetype(fp, 22) if fp else ImageFont.load_default()
    for i, (cap, p) in enumerate(items):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + pad), pad + r * (th + hdr + pad)
        draw.text((x + 4, y + 4), cap, fill=(255, 224, 102), font=font)
        with Image.open(p) as im:
            sheet.paste(im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y + hdr))
    sheet.save(out_path, quality=88)


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    sys.path.insert(0, str(root / "src"))
    from ffutil import find_font
    imgs = sorted((root / "output" / "keyframes").glob("kf_*.png"))
    if not imgs:
        raise SystemExit("没有关键帧，先运行 python src/render.py --keyframes")
    out = root / "output" / "keyframes_overview.jpg"
    contact_sheet([(p.stem[3:], p) for p in imgs], out, find_font)
    print(f"已拼好 {len(imgs)} 张：{out}")


if __name__ == "__main__":
    main()
