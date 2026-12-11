from flask import Flask, render_template, request, jsonify
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from zoneinfo import ZoneInfo
import base64
import io
import os

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "static", "logo.jpg")
FONT_PATH = os.path.join(BASE_DIR, "static", "fonts", "NotoSansSC-Regular.ttf")


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/generate', methods=['POST'])
def generate():
    try:
        customer = request.form.get('customer', '').strip() or '-'

        items = request.form.getlist('item[]')
        qtys = request.form.getlist('qty[]')
        prices = request.form.getlist('price[]')
        delivery = int(request.form['delivery'])

        invoice_rows = []
        subtotal = 0

        for i in range(len(items)):
            qty_val = int(qtys[i])
            unit_price_val = int(prices[i])

            row_total = qty_val * unit_price_val
            subtotal += row_total

            invoice_rows.append((
                items[i],
                str(qty_val),
                f"{unit_price_val:,} MMK",
                f"{row_total:,} MMK"
            ))

        invoice_rows.append(("车费 (Delivery)", "1", f"{delivery:,} MMK", f"{delivery:,} MMK"))
        total = subtotal + delivery

        # ----------------------------------------------------
        # LOGO: fit inside a 600 x 320 box, keep aspect ratio
        # ----------------------------------------------------
        logo_w, logo_h = 600, 150
        logo_exists = False

        if os.path.exists(LOGO_PATH):
            try:
                with Image.open(LOGO_PATH) as temp_logo:
                    orig_w, orig_h = temp_logo.size
                    scale = min(600 / orig_w, 320 / orig_h)
                    logo_w = int(orig_w * scale)
                    logo_h = int(orig_h * scale)
                    logo_exists = True
            except Exception as e:
                print(f"Error reading logo image: {e}")

        # Dynamic canvas height
        calculated_y = 100 + logo_h + 80
        calculated_y += 65 * 4
        calculated_y += 40 + 50
        calculated_y += 65 + 45
        calculated_y += len(invoice_rows) * 70
        calculated_y += 20 + 50 + 60 + 100

        canvas_width = 1200
        canvas_height = calculated_y

        img = Image.new("RGB", (canvas_width, canvas_height), "white")
        draw = ImageDraw.Draw(img)

        TEXT_COLOR = "#241014"
        MUTED_COLOR = "#85666A"
        BORDER_COLOR = "#E4D3CE"
        ACCENT_COLOR = "#5E1A2B"

        if os.path.exists(FONT_PATH):
            font_sm = ImageFont.truetype(FONT_PATH, 26)
            font_reg = ImageFont.truetype(FONT_PATH, 28)
            font_med = ImageFont.truetype(FONT_PATH, 32)
            font_lg = ImageFont.truetype(FONT_PATH, 38)
        else:
            font_sm = font_reg = font_med = font_lg = ImageFont.load_default()

        # Framed borders
        draw.rectangle([40, 40, canvas_width - 40, canvas_height - 40], outline=BORDER_COLOR, width=1)
        draw.rectangle([50, 50, canvas_width - 50, canvas_height - 50], outline=BORDER_COLOR, width=2)

        if logo_exists:
            with Image.open(LOGO_PATH) as logo_src:
                logo = logo_src.convert("RGB").resize((logo_w, logo_h), Image.Resampling.LANCZOS)
            logo_x = (canvas_width - logo_w) // 2
            img.paste(logo, (logo_x, 100))
        else:
            draw.text((canvas_width // 2 - 160, 130), "IRIS FLOWER ART", fill=TEXT_COLOR, font=font_lg)

        y = 100 + logo_h + 80

        label_col_x = 120
        val_col_x = 420

        mm_time = datetime.now(ZoneInfo("Asia/Yangon"))

        meta_items = [
            ("TELEPHONE", "09779013528 / 09778869666"),
            ("ADDRESS", "FMI City / Thazin 6 Street / D39-D40"),
            ("DATE / TIME", mm_time.strftime("%d %B %Y — %H:%M:%S")),
            ("CLIENT", customer.upper())
        ]

        for label, val in meta_items:
            draw.text((label_col_x, y), label, fill=MUTED_COLOR, font=font_sm)

            if "\n" in val:
                for line in val.split("\n"):
                    draw.text((val_col_x, y), line, fill=TEXT_COLOR, font=font_reg)
                    y += 42
                y += 20
            else:
                draw.text((val_col_x, y), val, fill=TEXT_COLOR, font=font_reg)
                y += 65

        y += 40
        draw.line((100, y, canvas_width - 100, y), fill=BORDER_COLOR, width=1)
        y += 50

        col_item_x = 100
        col_unit_x = 550
        col_price_x = 680
        col_total_x = 1100

        draw.text((col_item_x, y), "ITEM DESCRIPTION", fill=MUTED_COLOR, font=font_sm)
        draw.text((col_unit_x, y), "QTY", fill=MUTED_COLOR, font=font_sm)
        draw.text((col_price_x, y), "UNIT PRICE", fill=MUTED_COLOR, font=font_sm)

        total_header_txt = "TOTAL AMOUNT"
        w_th = draw.textlength(total_header_txt, font=font_sm)
        draw.text((col_total_x - w_th, y), total_header_txt, fill=MUTED_COLOR, font=font_sm)

        y += 65
        draw.line((100, y, canvas_width - 100, y), fill=BORDER_COLOR, width=1)
        y += 45

        for r_item, r_qty, r_price, r_total in invoice_rows:
            draw.text((col_item_x, y), r_item, fill=TEXT_COLOR, font=font_med)
            draw.text((col_unit_x, y), r_qty, fill=TEXT_COLOR, font=font_reg)
            draw.text((col_price_x, y), r_price, fill=TEXT_COLOR, font=font_reg)

            w_tr = draw.textlength(r_total, font=font_reg)
            draw.text((col_total_x - w_tr, y), r_total, fill=TEXT_COLOR, font=font_reg)
            y += 70

        y += 20
        draw.line((100, y, canvas_width - 100, y), fill=ACCENT_COLOR, width=2)
        y += 50

        draw.text((col_item_x, y), "总计(Total)", fill=ACCENT_COLOR, font=font_lg)

        grand_total_str = f"{total:,} MMK"
        w_gt = draw.textlength(grand_total_str, font=font_lg)
        draw.text((col_total_x - w_gt, y), grand_total_str, fill=ACCENT_COLOR, font=font_lg)

        # Return the image inline (base64) so it also works on serverless hosts
        # like Vercel, where files written to /tmp are not shared between requests.
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=95)
        data_url = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

        return jsonify({"success": True, "file_url": data_url})

    except Exception as server_error:
        print(f"Voucher generation failed: {server_error}")
        return jsonify({"success": False, "error": str(server_error)}), 500


@app.route('/health')
def health():
    return "OK", 200


if __name__ == '__main__':
    app.run(debug=True)
