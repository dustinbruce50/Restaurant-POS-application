import argparse
import json
import sys

from PIL import Image, ImageDraw, ImageFont

from receipt import PRINT_WIDTH_DOTS, print_receipt


def interpret_output(data):
    """
    Read the captured ESC/POS bytes as receipt draw events. 
    Takes raw ESC/POS bytes and returns a list of draw events
    """
    commands = {
        b"\x1b@": ("reset", 0),
        b"\x1bE": ("bold", 1),
        b"\x1ba": ("align", 1),
        b"\x1bt": ("code_page", 1),
        b"\x1bd": ("feed_lines", 1),
        b"\x1b-": ("underline", 1),
        b"\x1b!": ("print_mode", 1),
        b"\x1d!": ("character_size", 1),
        b"\x1b{": ("upside_down", 1),
        b"\x1db": ("smoothing", 1),
        b"\x1bM": ("font", 1),
        b"\x1dB": ("reverse", 1),
    }

    events = []
    offset = 0
    encoding = "cp437"

    while offset < len(data):
        byte = data[offset]
        if byte == 0x09:
            events.append({"kind": "tab"})
            offset += 1
            continue
        if byte == 0x0A:
            events.append({"kind": "newline"})
            offset += 1
            continue

        if byte not in (0x1B, 0x1D):
            end = offset + 1
            while end < len(data) and data[end] not in (0x09,0x0A, 0x1B, 0x1D):
                end += 1
            events.append({"kind": "text", "text": data[offset:end].decode(encoding)})
            offset = end
            continue

        prefix = data[offset:offset + 2]
        if prefix == b"\x1bD":
            end = data.find(b"\x00", offset + 2)
            if end == -1:
                raise ValueError(f"Incomplete tab stops command at byte {offset}")
            events.append({"kind": "tab_stops", "args": list(data[offset + 2:end])})
            offset = end + 1
            continue
        if prefix == b"\x1dV":
            kind = "cut"
            mode = data[offset + 2:offset + 3]
            count = 2 if mode in (b"A", b"B", b"a", b"b", b"g", b"h") else 1
        elif prefix in commands:
            kind, count = commands[prefix]
        else:
            raise ValueError(f'Unsupported ESC/POS command at byte {offset}: {prefix.hex()}')
        end = offset + 2 + count
        if end > len(data):
            raise ValueError(f"Incomplete {kind} command at byte {offset}")

        args = list(data[offset + 2:end])
        if kind == "code_page" and args[0] != 0:
            raise ValueError(f"Unsupported code page {args[0]} at byte {offset}")

        events.append({"kind": kind, "args": args})
        offset = end

    return events


def render_receipt(events):
    """
    Take draw events from interpreter and render them line by line
    """

    width = PRINT_WIDTH_DOTS
    padding = 12
    font_path = (
        "node_modules/next/dist/next-devtools/server/font/geist-mono-latin.woff2"
    )
    font = ImageFont.truetype(font_path, 19)
    ascent, descent = font.getmetrics()
    line_height = ascent + descent + 2
    cell_width = font.getlength("0")

    image = Image.new("RGB", (width, 600), "white")
    draw = ImageDraw.Draw(image)

    align = 0
    bold = False
    tab_stops = [padding + column * cell_width for column in range(8, 249, 8)]
    x = padding
    y = padding

    for event in events:
        kind = event["kind"]

        if kind == "bold":
            bold = bool(event["args"][0] & 1)

        elif kind == "align":
            value = event["args"][0]
            align = value - 48 if 48 <= value <= 50 else value

        elif kind == "tab_stops":
            tab_stops = [
                padding + column * cell_width for column in event["args"]
            ]

        elif kind == "tab":
            x = next((stop for stop in tab_stops if stop > x), x)

        elif kind == "text":
            text = event["text"]
            stroke = 1 if bold else 0
            left, _, right, _ = draw.textbbox(
                (0, 0), text, font=font, stroke_width=stroke
            )
            text_width = right - left

            if align == 1:
                draw_x = (width - text_width) / 2 - left
            elif align == 2:
                draw_x = width - padding - text_width - left
            else:
                draw_x = x

            draw.text(
                (draw_x, y), text, font=font, fill="black", stroke_width=stroke
            )
            x += draw.textlength(text, font=font)

        elif kind == "newline":
            x = padding
            y += line_height

        elif kind == "feed_lines":
            x = padding
            y += event["args"][0] * line_height

        elif kind == "cut":
            break

    return image.crop((0, 0, width, min(image.height, y + padding)))


def write_preview(data, output):
    """Render captured ESC/POS bytes to a binary PNG stream."""
    image = render_receipt(interpret_output(data))
    image.save(output, format="PNG")


def main(printer):
    parser = argparse.ArgumentParser(description="Dummy printer for testing")
    parser.add_argument("-r", "--receipt", type=str, help="Receipt text to print")
    parser.add_argument("--output", help="Save the preview PNG to a file")
    args = parser.parse_args()

    print_receipt(printer, json.loads(args.receipt))
    if args.output:
        with open(args.output, "wb") as output:
            write_preview(printer.output, output)
    else:
        # API mode reserves stdout for PNG bytes.
        write_preview(printer.output, sys.stdout.buffer)
