from flask import Flask, render_template, request, jsonify
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from zoneinfo import ZoneInfo
import base64
import io
import os

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Font files are expected inside: static/fonts/
# NotoSansSC-Regular.ttf supports the Chinese shop name.
FONT_PATH = os.path.join(BASE_DIR, "static", "fonts", "NotoSansSC-Regular.ttf")

# Optional: add CormorantGaramond-SemiBold.ttf to static/fonts/
# If it is not present, the English shop name uses the Noto Sans fallback.
SERIF_FONT_PATH = os.path.join(
    BASE_DIR, "static", "fonts", "CormorantGaramond-SemiBold.ttf"
)


@app.route('/')
def home():
    return render_template('index.html')


def load_font(size, preferred_path=None):
    """Load a bundled TrueType font, with a safe Pillow fallback."""
    font_path = preferred_path if preferred_path and os.path.exists(preferred_path) else FONT_PATH

    if os.path.exists(font_path):
        try:
            return ImageFont.truetype(font_path, size)
        except OSError:
            pass

    # Pillow's default font is a last-resort fallback.
    return ImageFont.load_default()


def centered_text(draw, text, center_x, y, font, fill):
    """Draw text centered horizontally."""
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    draw.text((center_x - text_width / 2, y), text, fill=fill, font=font)


@app.route('/generate', methods=['POST'])
def generate():
    try:
        customer = request.form.get('customer', '').strip() or '-'

        items = request.form.getlist('item[]')
        qtys = request.form.getlist('qty[]')
        prices = request.form.getlist('price[]')
        delivery_raw = request.form.get('delivery', '0').strip()

        # Validate parallel form arrays before using the same index.
        # This prevents an item, quantity, or price from shifting onto another row.
        if not (len(items) == len(qtys) == len(prices)):
            raise ValueError(
                "The item, quantity, and price fields do not match. "
                "Please check the order rows and try again."
            )

        if not items:
            raise ValueError("Please add at least one item.")

        delivery = int(delivery_raw or 0)
        if delivery < 0:
            raise ValueError("Delivery fee cannot be negative.")

        invoice_rows = []
        subtotal = 0

        # Each item is paired with its quantity and price using the same index.
        for index, item_name in enumerate(items):
            item_name = item_name.strip() or '-'
            qty_val = int(qtys[index])
            unit_price_val = int(prices[index])

            if qty_val < 1:
                raise ValueError(f"Quantity for row {index + 1} must be at least 1.")
            if unit_price_val < 0:
                raise ValueError(f"Price for row {index + 1} cannot be negative.")

            row_total = qty_val * unit_price_val
            subtotal += row_total

            invoice_rows.append((
                item_name,
                str(qty_val),
                f"{unit_price_val:,} MMK",
                f"{row_total:,} MMK"
            ))

        invoice_rows.append((
            "车费 (Delivery)",
            "1",
            f"{delivery:,} MMK",
            f"{delivery:,} MMK"
        ))
        total = subtotal + delivery

        # ----------------------------------------------------
        # WHITE VOUCHER HEADER - TYPOGRAPHY ONLY, NO LOGO
        # ----------------------------------------------------
        canvas_width = 1200

        # Font sizes and header spacing are fixed so the shop name
        # always stays in the same position at the top of the voucher.
        font_sm = load_font(25, FONT_PATH)
        font_reg = load_font(28, FONT_PATH)
        font_med = load_font(32, FONT_PATH)
        font_lg = load_font(40, FONT_PATH)

        chinese_brand_font = load_font(76, FONT_PATH)
        english_brand_font = load_font(49, SERIF_FONT_PATH)
        tagline_font = load_font(20, FONT_PATH)

        # Voucher header layout:
        # Chinese shop name -> English name -> small divider/tagline -> order details.
        header_top = 105
        header_bottom = 340
        y_start = header_bottom + 35

        # Dynamic canvas height. Metadata uses four rows of 65px,
        # followed by the table, item rows, total and bottom padding.
        meta_height = 4 * 65
        table_heading_height = 65 + 45
        rows_height = len(invoice_rows) * 70
        footer_height = 20 + 50 + 60 + 100

        calculated_y = (
            y_start
            + meta_height
            + 40
            + 50
            + table_heading_height
            + rows_height
            + footer_height
        )

        canvas_height = max(900, calculated_y)

        img = Image.new("RGB", (canvas_width, canvas_height), "#FFFFFF")
        draw = ImageDraw.Draw(img)

        # White-background voucher palette.
        TEXT_COLOR = "#241014"
        MUTED_COLOR = "#85666A"
        BORDER_COLOR = "#E8DAD6"
        ACCENT_COLOR = "#5E1A2B"
        BRAND_COLOR = "#5E1A2B"
        SUB_BRAND_COLOR = "#9A777B"
        DECOR_COLOR = "#D8B9B5"

        # Reload text fonts after defining the palette (same font sizes).
        font_sm = load_font(25, FONT_PATH)
        font_reg = load_font(28, FONT_PATH)
        font_med = load_font(32, FONT_PATH)
        font_lg = load_font(40, FONT_PATH)

        # Framed borders.
        draw.rectangle(
            [40, 40, canvas_width - 40, canvas_height - 40],
            outline=BORDER_COLOR,
            width=1
        )
        draw.rectangle(
            [50, 50, canvas_width - 50, canvas_height - 50],
            outline=BORDER_COLOR,
            width=2
        )

        # ----------------------------------------------------
        # LUXURY TYPOGRAPHIC SHOP BRANDING ON WHITE
        # ----------------------------------------------------
        center_x = canvas_width // 2

        centered_text(
            draw,
            "爱蕊思花坊",
            center_x,
            header_top,
            chinese_brand_font,
            BRAND_COLOR
        )

        centered_text(
            draw,
            "Iris Flower Art",
            center_x,
            header_top + 100,
            english_brand_font,
            BRAND_COLOR
        )

        # Delicate divider with a small centered diamond.
        divider_y = header_top + 178
        divider_width = 270
        draw.line(
            (
                center_x - divider_width // 2,
                divider_y,
                center_x - 12,
                divider_y
            ),
            fill=DECOR_COLOR,
            width=2
        )
        draw.line(
            (
                center_x + 12,
                divider_y,
                center_x + divider_width // 2,
                divider_y
            ),
            fill=DECOR_COLOR,
            width=2
        )
        diamond_size = 6
        draw.polygon(
            [
                (center_x, divider_y - diamond_size),
                (center_x + diamond_size, divider_y),
                (center_x, divider_y + diamond_size),
                (center_x - diamond_size, divider_y)
            ],
            fill=ACCENT_COLOR
        )

        centered_text(
            draw,
            "FLORAL ART & DESIGN",
            center_x,
            header_top + 198,
            tagline_font,
            SUB_BRAND_COLOR
        )

        # A little breathing room between branding and voucher information.
        y = y_start

        label_col_x = 120
        val_col_x = 420

        mm_time = datetime.now(ZoneInfo("Asia/Yangon"))

        meta_items = [
            ("TELEPHONE", "09779013528 / 09778869666"),
            ("ADDRESS", "FMI City / Thazin 6 Street / D39-D40"),
            ("DATE / TIME", mm_time.strftime("%d %B %Y — %H:%M:%S")),
            ("CLIENT", customer.upper())
        ]

        for label, value in meta_items:
            draw.text(
                (label_col_x, y),
                label,
                fill=MUTED_COLOR,
                font=font_sm
            )
            draw.text(
                (val_col_x, y),
                value,
                fill=TEXT_COLOR,
                font=font_reg
            )
            y += 65

        y += 40
        draw.line(
            (100, y, canvas_width - 100, y),
            fill=BORDER_COLOR,
            width=1
        )
        y += 50

        # Table columns. Keep these x positions consistent for every row.
        col_item_x = 100
        col_unit_x = 550
        col_price_x = 680
        col_total_x = 1100

        draw.text(
            (col_item_x, y),
            "ITEM DESCRIPTION",
            fill=MUTED_COLOR,
            font=font_sm
        )
        draw.text(
            (col_unit_x, y),
            "QTY",
            fill=MUTED_COLOR,
            font=font_sm
        )
        draw.text(
            (col_price_x, y),
            "UNIT PRICE",
            fill=MUTED_COLOR,
            font=font_sm
        )

        total_header_txt = "TOTAL AMOUNT"
        total_header_width = draw.textlength(total_header_txt, font=font_sm)
        draw.text(
            (col_total_x - total_header_width, y),
            total_header_txt,
            fill=MUTED_COLOR,
            font=font_sm
        )

        y += 65
        draw.line(
            (100, y, canvas_width - 100, y),
            fill=BORDER_COLOR,
            width=1
        )
        y += 45

        # Draw each complete row together so item/qty/price/total alignment
        # cannot drift because of separate list indexing.
        for row_item, row_qty, row_price, row_total in invoice_rows:
            draw.text(
                (col_item_x, y),
                row_item,
                fill=TEXT_COLOR,
                font=font_med
            )
            draw.text(
                (col_unit_x, y),
                row_qty,
                fill=TEXT_COLOR,
                font=font_reg
            )
            draw.text(
                (col_price_x, y),
                row_price,
                fill=TEXT_COLOR,
                font=font_reg
            )

            row_total_width = draw.textlength(row_total, font=font_reg)
            draw.text(
                (col_total_x - row_total_width, y),
                row_total,
                fill=TEXT_COLOR,
                font=font_reg
            )
            y += 70

        y += 20
        draw.line(
            (100, y, canvas_width - 100, y),
            fill=ACCENT_COLOR,
            width=2
        )
        y += 50

        draw.text(
            (col_item_x, y),
            "总计(Total)",
            fill=ACCENT_COLOR,
            font=font_lg
        )

        grand_total_str = f"{total:,} MMK"
        grand_total_width = draw.textlength(grand_total_str, font=font_lg)
        draw.text(
            (col_total_x - grand_total_width, y),
            grand_total_str,
            fill=ACCENT_COLOR,
            font=font_lg
        )

        # Return the image inline (base64), compatible with serverless hosts
        # such as Vercel where files written to /tmp are not shared between requests.
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=95, optimize=True)
        data_url = (
            "data:image/jpeg;base64,"
            + base64.b64encode(buffer.getvalue()).decode("ascii")
        )

        return jsonify({
            "success": True,
            "file_url": data_url
        })

    except Exception as server_error:
        print(f"Voucher generation failed: {server_error}")
        return jsonify({
            "success": False,
            "error": str(server_error)
        }), 500


@app.route('/health')
def health():
    return "OK", 200


if __name__ == '__main__':
    app.run(debug=True)
