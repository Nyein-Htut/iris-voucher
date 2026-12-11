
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

# Font files
CHINESE_FONT_PATH = os.path.join(
    FONT_DIR, "NotoSansSC-Regular.ttf"
)

SERIF_FONT_PATH = os.path.join(
    FONT_DIR, "CormorantGaramond-SemiBold.ttf"
)

# ---------------------------------------------------------
# LUXURY CAPPUCCINO COLOR PALETTE
# ---------------------------------------------------------

COLORS = {
    "background": "#FFFCF7",
    "paper": "#FFFEFB",
    "espresso": "#3B2A22",
    "coffee": "#624638",
    "muted": "#917B6D",
    "champagne": "#B69A79",
    "border": "#E5D9CC",
    "soft_border": "#F0E8DE",
    "table_header": "#F3ECE2",
    "row_alt": "#FAF6F0",
    "white": "#FFFFFF",
}


# ---------------------------------------------------------
# FONT HELPERS
# ---------------------------------------------------------

def load_font(size, preferred_path=None):
    """Load a font with a safe fallback."""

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


def text_width(draw, text, font):
    return draw.textlength(str(text), font=font)


def centered_text(draw, text, center_x, y, font, fill):
    width = text_width(draw, text, font)
    draw.text(
        (center_x - width / 2, y),
        text,
        font=font,
        fill=fill
    )


def right_text(draw, text, right_x, y, font, fill):
    width = text_width(draw, text, font)
    draw.text(
        (right_x - width, y),
        text,
        font=font,
        fill=fill
    )


def wrap_text(draw, text, font, max_width):
    """Wrap text without allowing it to overflow its column."""

    text = str(text)
    if not text:
        return ["-"]

    lines = []
    current_line = ""

    for character in text:
        candidate = current_line + character

        if text_width(draw, candidate, font) <= max_width:
            current_line = candidate
        else:
            if current_line:
                lines.append(current_line.rstrip())

            current_line = character.lstrip()

    if current_line:
        lines.append(current_line)

    return lines or ["-"]


def draw_lines(draw, lines, x, y, font, fill, line_height):
    for line in lines:
        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill
        )
        y += line_height

    return y


def draw_rounded_rectangle(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(
        box,
        radius=radius,
        fill=fill,
        outline=outline,
        width=width
    )


# ---------------------------------------------------------
# FLASK HOME
# ---------------------------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# ---------------------------------------------------------
# VOUCHER GENERATION
# ---------------------------------------------------------

@app.route("/generate", methods=["POST"])
def generate():

    try:
        customer = request.form.get(
            "customer", ""
        ).strip() or "-"

        items = request.form.getlist("item[]")
        qtys = request.form.getlist("qty[]")
        prices = request.form.getlist("price[]")

        delivery_raw = request.form.get(
            "delivery", "0"
        ).strip()

        # -------------------------------------------------
        # VALIDATION
        # -------------------------------------------------

        if not (
            len(items) == len(qtys) == len(prices)
        ):
            raise ValueError(
                "Item, quantity and price fields do not match. "
                "Please check the order rows."
            )

        if not items:
            raise ValueError(
                "Please add at least one item."
            )

        delivery = int(delivery_raw or 0)

        if delivery < 0:
            raise ValueError(
                "Delivery fee cannot be negative."
            )

        # Each row is stored as one complete record.
        # This prevents indexes from shifting between columns.

        invoice_rows = []
        subtotal = 0

        for index, item_name in enumerate(items):

            item_name = item_name.strip() or "-"

            qty_val = int(qtys[index])
            unit_price_val = int(prices[index])

            if qty_val < 1:
                raise ValueError(
                    f"Quantity in row {index + 1} must be at least 1."
                )

            if unit_price_val < 0:
                raise ValueError(
                    f"Price in row {index + 1} cannot be negative."
                )

            row_total = qty_val * unit_price_val
            subtotal += row_total

            invoice_rows.append({
                "item": item_name,
                "qty": str(qty_val),
                "price": f"{unit_price_val:,} MMK",
                "total": f"{row_total:,} MMK",
            })

        invoice_rows.append({
            "item": "车费 (Delivery)",
            "qty": "1",
            "price": f"{delivery:,} MMK",
            "total": f"{delivery:,} MMK",
        })

        total = subtotal + delivery

        # -------------------------------------------------
        # CANVAS AND FONTS
        # -------------------------------------------------

        WIDTH = 1400

        font_brand_cn = load_font(
            76, CHINESE_FONT_PATH
        )

        font_brand_en = load_font(
            66, SERIF_FONT_PATH
        )

        font_tagline = load_font(
            22, CHINESE_FONT_PATH
        )

        font_section = load_font(
            22, CHINESE_FONT_PATH
        )

        font_label = load_font(
            20, CHINESE_FONT_PATH
        )

        font_value = load_font(
            27, CHINESE_FONT_PATH
        )

        font_table_header = load_font(
            21, CHINESE_FONT_PATH
        )

        font_item = load_font(
            27, CHINESE_FONT_PATH
        )

        font_total = load_font(
            40, CHINESE_FONT_PATH
        )

        font_footer = load_font(
            18, CHINESE_FONT_PATH
        )

        # Temporary drawing context for text measurement.
        measurement_image = Image.new(
            "RGB", (WIDTH, 100), COLORS["background"]
        )
        measure = ImageDraw.Draw(measurement_image)

        # -------------------------------------------------
        # LAYOUT DIMENSIONS
        # -------------------------------------------------

        LEFT = 90
        RIGHT = WIDTH - 90
        CONTENT_WIDTH = RIGHT - LEFT
        CENTER = WIDTH // 2

        # Branding
        HEADER_TOP = 105

        # Metadata section
        META_TOP = 420
        META_GAP = 24
        META_CARD_WIDTH = (CONTENT_WIDTH - META_GAP) // 2
        META_CARD_HEIGHT = 112

        # Table
        TABLE_TOP = META_TOP + META_CARD_HEIGHT * 2 + META_GAP + 55

        # Column positions
        ITEM_X = LEFT + 22
        QTY_CENTER = 760
        UNIT_RIGHT = 1050
        TOTAL_RIGHT = RIGHT - 22

        ITEM_MAX_WIDTH = QTY_CENTER - ITEM_X - 95

        # Prepare wrapped item names and calculate row heights.
        prepared_rows = []

        for row in invoice_rows:

            lines = wrap_text(
                measure,
                row["item"],
                font_item,
                ITEM_MAX_WIDTH
            )

            line_height = 39
            row_height = max(
                82,
                len(lines) * line_height + 34
            )

            prepared_rows.append({
                **row,
                "lines": lines,
                "height": row_height
            })

        TABLE_HEADER_HEIGHT = 76
        TABLE_HEADER_BOTTOM = TABLE_TOP + TABLE_HEADER_HEIGHT

        ROWS_START = TABLE_HEADER_BOTTOM + 4

        rows_total_height = sum(
            row["height"] for row in prepared_rows
        )

        # Total section and footer
        TOTAL_SECTION_TOP = (
            ROWS_START + rows_total_height + 34
        )

        FOOTER_BOTTOM_PADDING = 90

        CANVAS_HEIGHT = (
            TOTAL_SECTION_TOP + 180 + FOOTER_BOTTOM_PADDING
        )

        CANVAS_HEIGHT = max(
            1150, CANVAS_HEIGHT
        )

        # -------------------------------------------------
        # CREATE IMAGE
        # -------------------------------------------------

        img = Image.new(
            "RGB",
            (WIDTH, CANVAS_HEIGHT),
            COLORS["background"]
        )

        draw = ImageDraw.Draw(img)

        # -------------------------------------------------
        # OUTER FRAME
        # -------------------------------------------------

        draw.rectangle(
            [38, 38, WIDTH - 38, CANVAS_HEIGHT - 38],
            outline=COLORS["border"],
            width=2
        )

        draw.rectangle(
            [50, 50, WIDTH - 50, CANVAS_HEIGHT - 50],
            outline=COLORS["soft_border"],
            width=1
        )

        # Small champagne top accent.
        draw.line(
            [LEFT + 80, 76, RIGHT - 80, 76],
            fill=COLORS["champagne"],
            width=2
        )

        # -------------------------------------------------
        # BRAND HEADER
        # -------------------------------------------------

        centered_text(
            draw,
            "爱蕊思花坊",
            CENTER,
            HEADER_TOP,
            font_brand_cn,
            COLORS["espresso"]
        )

        centered_text(
            draw,
            "Iris Flower Art",
            CENTER,
            HEADER_TOP + 98,
            font_brand_en,
            COLORS["coffee"]
        )

        # Elegant divider with central diamond.
        divider_y = HEADER_TOP + 190
        divider_width = 250

        draw.line(
            [
                CENTER - divider_width // 2,
                divider_y,
                CENTER - 13,
                divider_y
            ],
            fill=COLORS["champagne"],
            width=2
        )

        draw.line(
            [
                CENTER + 13,
                divider_y,
                CENTER + divider_width // 2,
                divider_y
            ],
            fill=COLORS["champagne"],
            width=2
        )

        diamond = 7

        draw.polygon(
            [
                (CENTER, divider_y - diamond),
                (CENTER + diamond, divider_y),
                (CENTER, divider_y + diamond),
                (CENTER - diamond, divider_y),
            ],
            fill=COLORS["espresso"]
        )

        centered_text(
            draw,
            "FLORAL ART  ·  DESIGN  ·  VOUCHER",
            CENTER,
            HEADER_TOP + 220,
            font_tagline,
            COLORS["muted"]
        )

        # -------------------------------------------------
        # CUSTOMER INFORMATION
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
            ("CLIENT", customer.upper()),
        ]

        def draw_meta_card(x, y, label, value):

            card_width = META_CARD_WIDTH

            draw_rounded_rectangle(
                draw,
                [
                    x,
                    y,
                    x + card_width,
                    y + META_CARD_HEIGHT
                ],
                radius=12,
                fill=COLORS["paper"],
                outline=COLORS["border"],
                width=1
            )

            draw.text(
                (x + 22, y + 17),
                label,
                font=font_label,
                fill=COLORS["muted"]
            )

            value_lines = wrap_text(
                draw,
                value,
                font_value,
                card_width - 44
            )

            draw_lines(
                draw,
                value_lines[:2],
                x + 22,
                y + 51,
                font_value,
                COLORS["espresso"],
                34
            )

        meta_positions = [
            (LEFT, META_TOP),
            (LEFT + META_CARD_WIDTH + META_GAP, META_TOP),
            (LEFT, META_TOP + META_CARD_HEIGHT + META_GAP),
            (
                LEFT + META_CARD_WIDTH + META_GAP,
                META_TOP + META_CARD_HEIGHT + META_GAP
            )
        ]

        for index, (label, value) in enumerate(metadata):

            x, y = meta_positions[index]

            draw_meta_card(
                x, y, label, value
            )

        # -------------------------------------------------
        # ORDER TABLE HEADER
        # -------------------------------------------------

        draw_rounded_rectangle(
            draw,
            [
                LEFT,
                TABLE_TOP,
                RIGHT,
                TABLE_HEADER_BOTTOM
            ],
            radius=10,
            fill=COLORS["table_header"]
        )

        header_y = TABLE_TOP + 25

        draw.text(
            (ITEM_X, header_y),
            "ITEM DESCRIPTION",
            font=font_table_header,
            fill=COLORS["coffee"]
        )

        qty_header = "QTY"

        centered_text(
            draw,
            qty_header,
            QTY_CENTER,
            header_y,
            font_table_header,
            COLORS["coffee"]
        )

        right_text(
            draw,
            "UNIT PRICE",
            UNIT_RIGHT,
            header_y,
            font_table_header,
            COLORS["coffee"]
        )

        right_text(
            draw,
            "TOTAL AMOUNT",
            TOTAL_RIGHT,
            header_y,
            font_table_header,
            COLORS["coffee"]
        )

        # -------------------------------------------------
        # ORDER TABLE ROWS
        # -------------------------------------------------

        y = ROWS_START

        for index, row in enumerate(prepared_rows):

            row_height = row["height"]

            # Alternate subtle background colors.
            row_background = (
                COLORS["row_alt"]
                if index % 2 == 0
                else COLORS["paper"]
            )

            draw.rounded_rectangle(
                [
                    LEFT,
                    y,
                    RIGHT,
                    y + row_height - 5
                ],
                radius=8,
                fill=row_background
            )

            # Item name can use multiple lines.
            text_y = y + (
                row_height - len(row["lines"]) * 39
            ) // 2

            draw_lines(
                draw,
                row["lines"],
                ITEM_X,
                text_y,
                font_item,
                COLORS["espresso"],
                39
            )

            # Quantity centered.
            qty_width = text_width(
                draw,
                row["qty"],
                font_item
            )

            draw.text(
                (
                    QTY_CENTER - qty_width / 2,
                    y + row_height // 2 - 17
                ),
                row["qty"],
                font=font_item,
                fill=COLORS["espresso"]
            )

            # Prices aligned to the right.
            right_text(
                draw,
                row["price"],
                UNIT_RIGHT,
                y + row_height // 2 - 17,
                font_item,
                COLORS["coffee"]
            )

            right_text(
                draw,
                row["total"],
                TOTAL_RIGHT,
                y + row_height // 2 - 17,
                font_item,
                COLORS["espresso"]
            )

            y += row_height

        # -------------------------------------------------
        # TOTAL SECTION
        # -------------------------------------------------

        y = TOTAL_SECTION_TOP

        draw.line(
            [LEFT, y, RIGHT, y],
            fill=COLORS["champagne"],
            width=2
        )

        y += 42

        draw.text(
            (LEFT + 10, y),
            "总计  /  TOTAL",
            font=font_total,
            fill=COLORS["espresso"]
        )

        grand_total = f"{total:,} MMK"

        right_text(
            draw,
            grand_total,
            RIGHT - 10,
            y + 3,
            font_total,
            COLORS["espresso"]
        )

        # Small decorative line below total.
        y += 78

        draw.line(
            [LEFT, y, RIGHT, y],
            fill=COLORS["soft_border"],
            width=1
        )

        # -------------------------------------------------
        # FOOTER
        # -------------------------------------------------

        centered_text(
            draw,
            "Thank you for choosing Iris Flower Art",
            CENTER,
            y + 35,
            font_footer,
            COLORS["muted"]
        )

        centered_text(
            draw,
            "爱蕊思花坊",
            CENTER,
            y + 63,
            font_footer,
            COLORS["champagne"]
        )

        # -------------------------------------------------
        # EXPORT JPEG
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


# ---------------------------------------------------------
# HEALTH CHECK
# ---------------------------------------------------------

@app.route("/health")
def health():
    return "OK", 200


if __name__ == "__main__":
    app.run(debug=True)
