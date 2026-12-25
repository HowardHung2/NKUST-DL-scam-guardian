"""Draw made-up SMS screenshots for testing (all content is fake).

Run: uv run python eval/make_screenshots.py  -> data/samples/sms_*.png
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "data" / "samples"
FONT = "/System/Library/Fonts/STHeiti Medium.ttc"

SAMPLES = {
    "sms_scam_parcel": ("+855 97 812 3456",
                        "【中華郵政】您的包裹因地址不完整派送失敗，請於24小時內點擊以下連結補繳運費25元並重新確認地址，"
                        "逾期將退回寄件人：https://post-tw-delivery.top/pay?id=8812"),
    "sms_legit_bank": ("玉山銀行",
                       "【玉山銀行】您的信用卡本期帳單已出帳，應繳金額3,280元，繳款截止日1/15。"
                       "本行絕不會以簡訊要求您提供密碼或驗證碼，如有疑問請撥打信用卡背面客服專線。"),
}


def wrap(text: str, font, width: int, draw) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    return lines + [cur]


def draw_sms(sender: str, body: str, path: Path) -> None:
    w, h = 720, 900
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    title = ImageFont.truetype(FONT, 34)
    small = ImageFont.truetype(FONT, 24)
    text = ImageFont.truetype(FONT, 30)
    d.rectangle([0, 0, w, 140], fill=(245, 245, 247))
    d.text((w // 2, 60), sender, font=title, fill="black", anchor="mm")
    d.text((w // 2, 105), "簡訊", font=small, fill=(120, 120, 120), anchor="mm")
    d.text((w // 2, 190), "今天 上午 9:41", font=small, fill=(140, 140, 140), anchor="mm")
    lines = wrap(body, text, 520, d)
    box_h = 40 * len(lines) + 40
    d.rounded_rectangle([30, 230, 600, 230 + box_h], radius=28, fill=(233, 233, 235))
    for i, line in enumerate(lines):
        d.text((55, 250 + 40 * i), line, font=text, fill="black")
    img.save(path)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (sender, body) in SAMPLES.items():
        draw_sms(sender, body, OUT / f"{name}.png")
        print("wrote", OUT / f"{name}.png")
