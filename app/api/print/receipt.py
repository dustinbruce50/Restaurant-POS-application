from textwrap import wrap


PRINT_WIDTH_DOTS = 576  # Printable width for the 80 mm, 48-column profile.
LINE_COLUMNS = 48


def print_receipt(printer, receipt):
    """Send receipt text and ESC/POS commands to the supplied printer."""
    # Initialize defaults before writing receipt content.
    printer.set_with_default()
    #initilize 2 lists for descriptions and prices to be printed on the receipt
    #this assists with the preferred left and right alignment of the receipt items and prices
    descriptions = []
    prices = []
    for item in receipt["items"]:
        descriptions.append(f"{item['qty']} x {item['name']}")
        prices.append(f"${item['cents'] / 100:.2f}")

    descriptions.append("Subtotal:")
    prices.append(f"${receipt['subtotal'] / 100:.2f}")
    for tax_line in receipt["taxLines"]:
        descriptions.append(f"{tax_line['label']}")
        prices.append(f"${tax_line['cents'] / 100:.2f}")

    descriptions.append(f"Total:")
    prices.append(f"${receipt['total'] / 100:.2f}")
    #pass the aggregated data to the printer, converting to
    #command sequences for the ESC/POS printer
    ##RECEIPT STYLING
    printer.set(align="center", bold=True)
    printer.textln("KansResto POS")
    printer.set(bold=False)
    printer.textln(receipt['orderId'] + " | " + receipt['table'])
    printer.print_and_feed(2)
    printer.set(align="left")
    for description, price in zip(descriptions, prices):
        if description == "Subtotal:":
            printer.ln(2)

        label_width = max(1, LINE_COLUMNS - len(price) - 1)
        label_lines = wrap(description, width=label_width) or [""]
        for line in label_lines[:-1]:
            printer.textln(line)
        printer.textln(f"{label_lines[-1]:<{label_width}} {price}")

    printer.print_and_feed(2)
