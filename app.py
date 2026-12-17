from flask import Flask, render_template, request, jsonify
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from zoneinfo import ZoneInfo
import base64
import io
import os

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(BASE_DIR, "static", "fonts")

CHINESE_FONT_PATH = os.path.join(
    FONT_DIR, "NotoSansSC-Regular.ttf"
)

ENGLISH_SERIF_PATH = os.path.join(
    FONT_DIR, "CormorantGaramond-SemiBold.ttf"
)

KPAY_PATH = os.path.join(BASE_DIR, "static", "kpay.jpg")


# =========================================================
# IRIS FLOWER ART - CAPPUCCINO PALETTE
# =========================================================

PAPER = "#FCF9F3"
WHITE = "#FFFEFB"
ESPRESSO = "#382820"
COFFEE = "#604A3D"
MUTED = "#88776B"
CHAMPAGNE = "#B69A78"
BORDER = "#E5DCD0"
LIGHT_LINE = "#EEE7DD"


# =========================================================
# FONT HELPERS
# =========================================================

def load_font(size, preferred_path=None):

    paths = []

    if preferred_path:
        paths.append(preferred_path)

    paths.extend([
        CHINESE_FONT_PATH,
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ])

    for path in paths:

        if path and os.path.exists(path):

            try:
                return ImageFont.truetype(path, size)

            except OSError:
                continue

    return ImageFont.load_default()


def measure_text(draw, text, font):
    return draw.textlength(str(text), font=font)


def centered_text(draw, text, center_x, y, font, fill):

    width = measure_text(draw, text, font)

    draw.text(
        (center_x - width / 2, y),
        str(text),
        font=font,
        fill=fill
    )


def right_text(draw, text, right_x, y, font, fill):

    width = measure_text(draw, text, font)

    draw.text(
        (right_x - width, y),
        str(text),
        font=font,
        fill=fill
    )


def wrap_text(draw, text, font, max_width):

    text = str(text).strip()

    if not text:
        return ["-"]

    lines = []

    for paragraph in text.splitlines():

        if not paragraph:
            lines.append("")
            continue

        current = ""

        for char in paragraph:

            candidate = current + char

            if measure_text(draw, candidate, font) <= max_width:
                current = candidate

            else:

                if current:
                    lines.append(current.rstrip())

                current = char.lstrip()

        if current:
            lines.append(current)

    return lines or ["-"]


def draw_wrapped(draw, lines, x, y, font, fill, line_height):

    for line in lines:

        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill
        )

        y += line_height

    return y


def draw_separator(draw, x1, y, x2, color=BORDER, width=1):

    draw.line(
        (x1, y, x2, y),
        fill=color,
        width=width
    )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    return render_template("index.html")


# =========================================================
# GENERATE VOUCHER
# =========================================================

@app.route("/generate", methods=["POST"])
def generate():

    try:

        # -------------------------------------------------
        # 1. READ FORM DATA
        # -------------------------------------------------

        customer = request.form.get(
            "customer", ""
        ).strip() or "-"

        items = request.form.getlist("item[]")
        qtys = request.form.getlist("qty[]")
        prices = request.form.getlist("price[]")

        delivery_raw = request.form.get(
            "delivery", "0"
        ).strip()

        # Validate parallel arrays before indexing.
        if not (len(items) == len(qtys) == len(prices)):

            raise ValueError(
                "The item, quantity and price fields do not match. "
                "Please check your order rows."
            )

        if not items:
            raise ValueError("Please add at least one item.")

        delivery = int(delivery_raw or 0)

        if delivery < 0:
            raise ValueError("Delivery fee cannot be negative.")

        # -------------------------------------------------
        # 2. PREPARE INVOICE ROWS
        # -------------------------------------------------

        invoice_rows = []
        subtotal = 0

        for index, item_name in enumerate(items):

            item_name = item_name.strip() or "-"

            qty_value = int(qtys[index])
            price_value = int(prices[index])

            if qty_value < 1:

                raise ValueError(
                    f"Quantity in row {index + 1} must be at least 1."
                )

            if price_value < 0:

                raise ValueError(
                    f"Price in row {index + 1} cannot be negative."
                )

            row_total = qty_value * price_value
            subtotal += row_total

            invoice_rows.append({
                "item": item_name,
                "qty": str(qty_value),
                "price": f"{price_value:,} MMK",
                "total": f"{row_total:,} MMK"
            })

        invoice_rows.append({
            "item": "车费 (Delivery)",
            "qty": "1",
            "price": f"{delivery:,} MMK",
            "total": f"{delivery:,} MMK"
        })

        grand_total = subtotal + delivery

        # -------------------------------------------------
        # 3. FONTS
        # -------------------------------------------------

        WIDTH = 1200

        font_chinese_brand = load_font(
            68, CHINESE_FONT_PATH
        )

        font_english_brand = load_font(
            57, ENGLISH_SERIF_PATH
        )

        font_tagline = load_font(
            19, CHINESE_FONT_PATH
        )

        font_label = load_font(
            18, CHINESE_FONT_PATH
        )

        font_value = load_font(
            23, CHINESE_FONT_PATH
        )

        font_table_header = load_font(
            18, CHINESE_FONT_PATH
        )

        font_item = load_font(
            23, CHINESE_FONT_PATH
        )

        font_total_label = load_font(
            31, CHINESE_FONT_PATH
        )

        font_total_value = load_font(
            35, ENGLISH_SERIF_PATH
        )

        font_payment_cn = load_font(
            23, CHINESE_FONT_PATH
        )

        font_payment_en = load_font(
            17, CHINESE_FONT_PATH
        )

        font_footer = load_font(
            18, ENGLISH_SERIF_PATH
        )

        # -------------------------------------------------
        # 4. LAYOUT
        # -------------------------------------------------

        LEFT = 100
        RIGHT = WIDTH - 100
        CENTER = WIDTH // 2

        BRAND_TOP = 105

        DETAILS_TOP = 390

        META_COL_GAP = 65
        META_COL_WIDTH = (
            RIGHT - LEFT - META_COL_GAP
        ) // 2

        META_ROW_GAP = 73

        TABLE_TOP = 590
        TABLE_HEADER_HEIGHT = 62

        TABLE_BOTTOM_HEADER = (
            TABLE_TOP + TABLE_HEADER_HEIGHT
        )

        ITEM_X = LEFT + 4
        ITEM_MAX_WIDTH = 360

        QTY_CENTER = 570
        UNIT_PRICE_RIGHT = 855
        TOTAL_RIGHT = RIGHT - 4

        ROW_LINE_HEIGHT = 33

        # -------------------------------------------------
        # 5. PREPARE ROW HEIGHTS
        # -------------------------------------------------

        temp_image = Image.new(
            "RGB", (WIDTH, 100), PAPER
        )

        measure_draw = ImageDraw.Draw(temp_image)

        prepared_rows = []

        for row in invoice_rows:

            item_lines = wrap_text(
                measure_draw,
                row["item"],
                font_item,
                ITEM_MAX_WIDTH
            )

            text_height = (
                len(item_lines) * ROW_LINE_HEIGHT
            )

            row_height = max(
                76,
                text_height + 50
            )

            prepared_rows.append({
                **row,
                "lines": item_lines,
                "height": row_height
            })

        rows_start = TABLE_BOTTOM_HEADER + 4

        total_rows_height = sum(
            row["height"] for row in prepared_rows
        )

        total_section_top = (
            rows_start + total_rows_height + 32
        )

        # -------------------------------------------------
        # 6. PAYMENT SECTION LAYOUT
        # -------------------------------------------------

        # Large KPay QR.
        QR_SIZE = 300

        PAYMENT_PADDING = 20

        PAYMENT_SECTION_HEIGHT = 350

        payment_section_top = (
            total_section_top + 145
        )

        payment_section_bottom = (
            payment_section_top + PAYMENT_SECTION_HEIGHT
        )

        # QR position.
        QR_X = RIGHT - QR_SIZE - PAYMENT_PADDING
        QR_Y = payment_section_top + 20

        # Payment instructions.
        PAYMENT_TEXT_RIGHT = QR_X - 30
        PAYMENT_TEXT_WIDTH = 440

        # Footer.
        FOOTER_X = LEFT + 5
        footer_y = payment_section_top + 165

        CANVAS_HEIGHT = max(
            1100,
            payment_section_bottom + 100
        )

        # -------------------------------------------------
        # 7. CREATE IMAGE
        # -------------------------------------------------

        img = Image.new(
            "RGB",
            (WIDTH, CANVAS_HEIGHT),
            PAPER
        )

        draw = ImageDraw.Draw(img)

        # -------------------------------------------------
        # 8. DOUBLE BORDER
        # -------------------------------------------------

        draw.rectangle(
            [40, 40, WIDTH - 40, CANVAS_HEIGHT - 40],
            outline=BORDER,
            width=1
        )

        draw.rectangle(
            [58, 58, WIDTH - 58, CANVAS_HEIGHT - 58],
            outline=LIGHT_LINE,
            width=1
        )

        draw.line(
            (LEFT + 100, 77, RIGHT - 100, 77),
            fill=CHAMPAGNE,
            width=1
        )

        # -------------------------------------------------
        # 9. BRAND HEADER
        # -------------------------------------------------

        centered_text(
            draw,
            "爱蕊思花坊",
            CENTER,
            BRAND_TOP,
            font_chinese_brand,
            ESPRESSO
        )

        centered_text(
            draw,
            "Iris Flower Art",
            CENTER,
            BRAND_TOP + 91,
            font_english_brand,
            COFFEE
        )

        divider_y = BRAND_TOP + 170
        divider_width = 210

        draw.line(
            (
                CENTER - divider_width // 2,
                divider_y,
                CENTER - 9,
                divider_y
            ),
            fill=CHAMPAGNE,
            width=2
        )

        draw.line(
            (
                CENTER + 9,
                divider_y,
                CENTER + divider_width // 2,
                divider_y
            ),
            fill=CHAMPAGNE,
            width=2
        )

        d = 5

        draw.polygon(
            [
                (CENTER, divider_y - d),
                (CENTER + d, divider_y),
                (CENTER, divider_y + d),
                (CENTER - d, divider_y)
            ],
            fill=CHAMPAGNE
        )

        centered_text(
            draw,
            "FLORAL ART  ·  DESIGN  ·  VOUCHER",
            CENTER,
            BRAND_TOP + 193,
            font_tagline,
            MUTED
        )

        # -------------------------------------------------
        # 10. CUSTOMER DETAILS
        # -------------------------------------------------

        mm_time = datetime.now(
            ZoneInfo("Asia/Yangon")
        )

        metadata = [
            ("TELEPHONE", "09779013528 / 09778869666"),
            ("ADDRESS", "FMI City / Thazin 6 Street / D39-D40"),
            (
                "DATE / TIME",
                mm_time.strftime("%d %B %Y  ·  %H:%M:%S")
            ),
            ("CLIENT", customer.upper())
        ]

        metadata_positions = [
            (LEFT, DETAILS_TOP),
            (
                LEFT + META_COL_WIDTH + META_COL_GAP,
                DETAILS_TOP
            ),
            (
                LEFT,
                DETAILS_TOP + META_ROW_GAP
            ),
            (
                LEFT + META_COL_WIDTH + META_COL_GAP,
                DETAILS_TOP + META_ROW_GAP
            )
        ]

        def draw_metadata(label, value, x, y):

            draw.text(
                (x, y),
                label,
                font=font_label,
                fill=MUTED
            )

            value_lines = wrap_text(
                draw,
                value,
                font_value,
                META_COL_WIDTH
            )

            draw_wrapped(
                draw,
                value_lines[:2],
                x,
                y + 29,
                font_value,
                ESPRESSO,
                31
            )

        for index, (label, value) in enumerate(metadata):

            x, y = metadata_positions[index]

            draw_metadata(
                label,
                value,
                x,
                y
            )

        # Balanced divider beneath customer details.
        details_separator_y = 566

        draw_separator(
            draw,
            LEFT,
            details_separator_y,
            RIGHT,
            BORDER,
            1
        )

        # -------------------------------------------------
        # 11. ORDER TABLE HEADER
        # -------------------------------------------------

        header_y = TABLE_TOP + 20

        draw.text(
            (ITEM_X, header_y),
            "ITEM DESCRIPTION",
            font=font_table_header,
            fill=MUTED
        )

        centered_text(
            draw,
            "QTY",
            QTY_CENTER,
            header_y,
            font_table_header,
            MUTED
        )

        right_text(
            draw,
            "UNIT PRICE",
            UNIT_PRICE_RIGHT,
            header_y,
            font_table_header,
            MUTED
        )

        right_text(
            draw,
            "TOTAL AMOUNT",
            TOTAL_RIGHT,
            header_y,
            font_table_header,
            MUTED
        )

        draw_separator(
            draw,
            LEFT,
            TABLE_BOTTOM_HEADER,
            RIGHT,
            CHAMPAGNE,
            2
        )

        # -------------------------------------------------
        # 12. ORDER ROWS
        # -------------------------------------------------

        y = rows_start

        for row in prepared_rows:

            row_height = row["height"]

            text_height = (
                len(row["lines"]) * ROW_LINE_HEIGHT
            )

            item_y = (
                y + (row_height - text_height) // 2
            )

            draw_wrapped(
                draw,
                row["lines"],
                ITEM_X,
                item_y,
                font_item,
                ESPRESSO,
                ROW_LINE_HEIGHT
            )

            # Quantity.
            qty_width = measure_text(
                draw,
                row["qty"],
                font_item
            )

            draw.text(
                (
                    QTY_CENTER - qty_width / 2,
                    y + row_height // 2 - 14
                ),
                row["qty"],
                font=font_item,
                fill=ESPRESSO
            )

            # Unit price.
            right_text(
                draw,
                row["price"],
                UNIT_PRICE_RIGHT,
                y + row_height // 2 - 14,
                font_item,
                COFFEE
            )

            # Row total.
            right_text(
                draw,
                row["total"],
                TOTAL_RIGHT,
                y + row_height // 2 - 14,
                font_item,
                ESPRESSO
            )

            y += row_height

            draw_separator(
                draw,
                LEFT,
                y,
                RIGHT,
                LIGHT_LINE,
                1
            )

        # -------------------------------------------------
        # 13. GRAND TOTAL
        # -------------------------------------------------

        y = total_section_top

        draw_separator(
            draw,
            LEFT,
            y,
            RIGHT,
            CHAMPAGNE,
            2
        )

        y += 37

        draw.text(
            (LEFT + 4, y),
            "总计  /  TOTAL",
            font=font_total_label,
            fill=ESPRESSO
        )

        total_string = f"{grand_total:,} MMK"

        right_text(
            draw,
            total_string,
            RIGHT - 4,
            y + 2,
            font_total_value,
            ESPRESSO
        )

        # -------------------------------------------------
        # 14. PAYMENT SECTION
        # -------------------------------------------------

        draw_separator(
            draw,
            LEFT,
            payment_section_top,
            RIGHT,
            BORDER,
            1
        )
        
        payment_cn = "请扫描此 KPay 二维码完成付款"
        payment_en = "Please scan this KPay QR code to make payment."

        payment_cn_lines = wrap_text(
            draw,
            payment_cn,
            font_payment_cn,
            PAYMENT_TEXT_WIDTH
        )

        payment_en_lines = wrap_text(
            draw,
            payment_en,
            font_payment_en,
            PAYMENT_TEXT_WIDTH
        )

                # Large bold reminder shown under the scan instructions.
        remark_lines = [
            "请在 KPay 备注中填写您的微信名称",
            "非常感谢！"
        ]
        font_remark = load_font(36, CHINESE_FONT_PATH)
        REMARK_COLOR = "#A3263A"   # deep red
        REMARK_GAP = 32
        REMARK_LINE_HEIGHT = 54

        text_block_height = (
            len(payment_cn_lines) * 35
            + 12
            + len(payment_en_lines) * 25
            + REMARK_GAP
            + len(remark_lines) * REMARK_LINE_HEIGHT
        )

        text_start_y = (
            payment_section_top
            + (PAYMENT_SECTION_HEIGHT - text_block_height) // 2
        )

        for line in payment_cn_lines:

            right_text(
                draw,
                line,
                PAYMENT_TEXT_RIGHT,
                text_start_y,
                font_payment_cn,
                ESPRESSO
            )

            text_start_y += 35

        text_start_y += 12

        for line in payment_en_lines:

            right_text(
                draw,
                line,
                PAYMENT_TEXT_RIGHT,
                text_start_y,
                font_payment_en,
                MUTED
            )

            text_start_y += 25

        text_start_y += REMARK_GAP

        for line in remark_lines:

            # The outline in the same colour makes the text bold,
            # since only the Regular font file is used.
            draw.text(
                (PAYMENT_TEXT_RIGHT, text_start_y),
                line,
                font=font_remark,
                fill=REMARK_COLOR,
                anchor="ra",
                stroke_width=1,
                stroke_fill=REMARK_COLOR
            )

            text_start_y += REMARK_LINE_HEIGHT
        # -------------------------------------------------
        # 15. LOAD AND DRAW KPAY QR IMAGE
        # -------------------------------------------------

        if os.path.exists(KPAY_PATH):

            try:

                with Image.open(KPAY_PATH) as source:

                    qr_image = source.convert("RGB")

                # Preserve original aspect ratio.
                qr_image.thumbnail(
                    (QR_SIZE, QR_SIZE),
                    Image.Resampling.LANCZOS
                )

                # White QR background.
                qr_card = Image.new(
                    "RGB",
                    (QR_SIZE, QR_SIZE),
                    WHITE
                )

                qr_x_offset = (
                    QR_SIZE - qr_image.width
                ) // 2

                qr_y_offset = (
                    QR_SIZE - qr_image.height
                ) // 2

                qr_card.paste(
                    qr_image,
                    (qr_x_offset, qr_y_offset)
                )

                # Paste QR card.
                img.paste(
                    qr_card,
                    (QR_X, QR_Y)
                )

                # Fine border around QR.
                draw.rectangle(
                    [
                        QR_X - 3,
                        QR_Y - 3,
                        QR_X + QR_SIZE + 2,
                        QR_Y + QR_SIZE + 2
                    ],
                    outline=BORDER,
                    width=2
                )

                # Account holder name underneath QR.
                centered_text(
                    draw,
                    "Kyaw Zin Thu",
                    QR_X + QR_SIZE // 2,
                    QR_Y + QR_SIZE + 12,
                    font_payment_cn,
                    ESPRESSO
                )

            except Exception:

                app.logger.exception(
                    "Could not load KPay QR image"
                )

                centered_text(
                    draw,
                    "QR unavailable",
                    QR_X + QR_SIZE // 2,
                    QR_Y + 120,
                    font_label,
                    MUTED
                )

        else:

            app.logger.warning(
                "KPay image not found at: %s",
                KPAY_PATH
            )

            centered_text(
                draw,
                "QR unavailable",
                QR_X + QR_SIZE // 2,
                QR_Y + 120,
                font_label,
                MUTED
            )


        # -------------------------------------------------
        # 16. EXPORT JPEG
        # -------------------------------------------------

        buffer = io.BytesIO()

        img.save(
            buffer,
            format="JPEG",
            quality=96,
            optimize=True,
            subsampling=0
        )

        data_url = (
            "data:image/jpeg;base64,"
            + base64.b64encode(
                buffer.getvalue()
            ).decode("ascii")
        )

        return jsonify({
            "success": True,
            "file_url": data_url
        })

    except (ValueError, TypeError, IndexError) as error:

        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    except Exception as server_error:

        app.logger.exception(
            "Voucher generation failed"
        )

        return jsonify({
            "success": False,
            "error": str(server_error)
        }), 500


# =========================================================
# HEALTH CHECK
# =========================================================

@app.route("/health")
def health():
    return "OK", 200


if __name__ == "__main__":
    app.run(debug=True)
