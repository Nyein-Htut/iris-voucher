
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
SOFT_FILL = "#F5F0E8"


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
    """Wrap text by character while respecting the column width."""

    text = str(text).strip()

    if not text:
        return ["-"]

    lines = []

    # Preserve intentional line breaks.
    paragraphs = text.splitlines()

    for paragraph in paragraphs:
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
        # 1. READ AND VALIDATE FORM DATA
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

        # Critical: all parallel arrays must have identical lengths.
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

        invoice_rows = []
        subtotal = 0

        # Keep each item's values together in one dictionary.
        # Never independently sort or shift these arrays.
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
        # 2. CANVAS AND TYPOGRAPHY
        # -------------------------------------------------

        WIDTH = 1200

        OUTER_MARGIN = 40
        INNER_MARGIN = 58

        LEFT = 100
        RIGHT = WIDTH - 100
        CENTER = WIDTH // 2

        # Chinese shop name
        font_chinese_brand = load_font(
            68, CHINESE_FONT_PATH
        )

        # English shop name
        font_english_brand = load_font(
            57, ENGLISH_SERIF_PATH
        )

        font_tagline = load_font(
            19, CHINESE_FONT_PATH
        )

        font_section = load_font(
            21, CHINESE_FONT_PATH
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

        font_footer = load_font(
            18, ENGLISH_SERIF_PATH
        )

        # Measurement context
        temp_image = Image.new("RGB", (WIDTH, 100), PAPER)
        measure_draw = ImageDraw.Draw(temp_image)

        # -------------------------------------------------
        # 3. BRANDING LAYOUT
        # -------------------------------------------------

        BRAND_TOP = 105

        BRAND_CHINESE_Y = BRAND_TOP
        BRAND_ENGLISH_Y = BRAND_TOP + 91
        BRAND_DIVIDER_Y = BRAND_TOP + 170
        BRAND_TAGLINE_Y = BRAND_TOP + 193

        # -------------------------------------------------
        # 4. CUSTOMER DETAILS LAYOUT
        # -------------------------------------------------

        DETAILS_TOP = 390

        META_COL_GAP = 65
        META_COL_WIDTH = (RIGHT - LEFT - META_COL_GAP) // 2

        META_LEFT_X = LEFT
        META_RIGHT_X = LEFT + META_COL_WIDTH + META_COL_GAP

        META_ROW_GAP = 73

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

        # Two editorial columns:
        # Telephone + date on the left.
        # Address + client on the right.
        metadata_positions = [
            (META_LEFT_X, DETAILS_TOP),
            (META_RIGHT_X, DETAILS_TOP),
            (META_LEFT_X, DETAILS_TOP + META_ROW_GAP),
            (META_RIGHT_X, DETAILS_TOP + META_ROW_GAP)
        ]

        # -------------------------------------------------
        # 5. TABLE LAYOUT
        # -------------------------------------------------

        TABLE_TOP = 590
        TABLE_HEADER_HEIGHT = 62

        TABLE_BOTTOM_HEADER = TABLE_TOP + TABLE_HEADER_HEIGHT

        ITEM_X = LEFT + 4
        ITEM_MAX_WIDTH = 360

        QTY_CENTER = 570
        UNIT_PRICE_RIGHT = 855
        TOTAL_RIGHT = RIGHT - 4

        ROW_LINE_HEIGHT = 33
        ROW_VERTICAL_PADDING = 25

        # Prepare rows and calculate dynamic heights.
        prepared_rows = []

        for row in invoice_rows:

            item_lines = wrap_text(
                measure_draw,
                row["item"],
                font_item,
                ITEM_MAX_WIDTH
            )

            text_height = len(item_lines) * ROW_LINE_HEIGHT

            row_height = max(
                76,
                text_height + ROW_VERTICAL_PADDING * 2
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

        footer_y = total_section_top + 130

        CANVAS_HEIGHT = max(
            1080,
            footer_y + 110
        )

        # -------------------------------------------------
        # 6. CREATE IMAGE
        # -------------------------------------------------

        img = Image.new(
            "RGB",
            (WIDTH, CANVAS_HEIGHT),
            PAPER
        )

        draw = ImageDraw.Draw(img)

        # -------------------------------------------------
        # 7. REFINED DOUBLE FRAME
        # -------------------------------------------------

        draw.rectangle(
            [
                OUTER_MARGIN,
                OUTER_MARGIN,
                WIDTH - OUTER_MARGIN,
                CANVAS_HEIGHT - OUTER_MARGIN
            ],
            outline=BORDER,
            width=1
        )

        draw.rectangle(
            [
                INNER_MARGIN,
                INNER_MARGIN,
                WIDTH - INNER_MARGIN,
                CANVAS_HEIGHT - INNER_MARGIN
            ],
            outline=LIGHT_LINE,
            width=1
        )

        # Very subtle champagne detail.
        draw.line(
            (LEFT + 100, 77, RIGHT - 100, 77),
            fill=CHAMPAGNE,
            width=1
        )

        # -------------------------------------------------
        # 8. BRAND HEADER
        # -------------------------------------------------

        centered_text(
            draw,
            "爱蕊思花坊",
            CENTER,
            BRAND_CHINESE_Y,
            font_chinese_brand,
            ESPRESSO
        )

        centered_text(
            draw,
            "Iris Flower Art",
            CENTER,
            BRAND_ENGLISH_Y,
            font_english_brand,
            COFFEE
        )

        # Delicate horizontal divider.
        divider_width = 210

        draw.line(
            (
                CENTER - divider_width // 2,
                BRAND_DIVIDER_Y,
                CENTER - 9,
                BRAND_DIVIDER_Y
            ),
            fill=CHAMPAGNE,
            width=2
        )

        draw.line(
            (
                CENTER + 9,
                BRAND_DIVIDER_Y,
                CENTER + divider_width // 2,
                BRAND_DIVIDER_Y
            ),
            fill=CHAMPAGNE,
            width=2
        )

        # Small center diamond.
        d = 5

        draw.polygon(
            [
                (CENTER, BRAND_DIVIDER_Y - d),
                (CENTER + d, BRAND_DIVIDER_Y),
                (CENTER, BRAND_DIVIDER_Y + d),
                (CENTER - d, BRAND_DIVIDER_Y)
            ],
            fill=CHAMPAGNE
        )

        centered_text(
            draw,
            "FLORAL ART  ·  DESIGN  ·  VOUCHER",
            CENTER,
            BRAND_TAGLINE_Y,
            font_tagline,
            MUTED
        )

        # -------------------------------------------------
        # 9. CUSTOMER DETAILS
        # -------------------------------------------------

        def draw_metadata(label, value, x, y, max_width):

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
                max_width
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
                y,
                META_COL_WIDTH
            )

        # Thin separator after details.
        details_separator_y = (
            DETAILS_TOP + META_ROW_GAP + 68
        )

        draw_separator(
            draw,
            LEFT,
            details_separator_y,
            RIGHT,
            BORDER,
            1
        )

        # -------------------------------------------------
        # 10. ORDER TABLE HEADER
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
        # 11. ORDER ROWS
        # -------------------------------------------------

        y = rows_start

        for index, row in enumerate(prepared_rows):

            row_height = row["height"]

            # Calculate vertical center for wrapped item text.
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

            # Quantity centered.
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

            # Unit price aligned right.
            right_text(
                draw,
                row["price"],
                UNIT_PRICE_RIGHT,
                y + row_height // 2 - 14,
                font_item,
                COFFEE
            )

            # Total aligned right.
            right_text(
                draw,
                row["total"],
                TOTAL_RIGHT,
                y + row_height // 2 - 14,
                font_item,
                ESPRESSO
            )

            y += row_height

            # Subtle separator between rows.
            draw_separator(
                draw,
                LEFT,
                y,
                RIGHT,
                LIGHT_LINE,
                1
            )

        # -------------------------------------------------
        # 12. GRAND TOTAL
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
        # 13. FOOTER
        # -------------------------------------------------

        footer_line_y = y + 73

        draw_separator(
            draw,
            LEFT + 150,
            footer_line_y,
            RIGHT - 150,
            LIGHT_LINE,
            1
        )

        centered_text(
            draw,
            "Thank you for choosing Iris Flower Art",
            CENTER,
            footer_line_y + 25,
            font_footer,
            MUTED
        )

        # -------------------------------------------------
        # 14. EXPORT IMAGE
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
