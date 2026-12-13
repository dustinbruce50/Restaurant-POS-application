import argparse
import json
import sys
from textwrap import wrap

from escpos.printer import Dummy, Network, Serial, Usb

from receipt import LINE_COLUMNS


def print_z_report(printer, report):
    """Print the seller, report number, and rows from zRows on 80 mm paper."""
    printer.set_with_default()
    printer.set(align="center", bold=True)
    for line in wrap(report["business"], width=LINE_COLUMNS):
        printer.textln(line)
    printer.set(bold=False)
    for line in wrap(f'Z-report {report["number"]}', width=LINE_COLUMNS):
        printer.textln(line)

    printer.set(align="left")
    printer.textln("-" * LINE_COLUMNS)
    for row in report["rows"]:
        if row.get("gap"):
            printer.textln("-" * LINE_COLUMNS)
        printer.set(bold=bool(row.get("bold")))

        label = row["label"]
        value = row["value"]
        if len(label) + len(value) + 1 <= LINE_COLUMNS:
            printer.textln(f"{label:<{LINE_COLUMNS - len(value)}}{value}")
        else:
            for line in wrap(label, width=LINE_COLUMNS):
                printer.textln(line)
            for line in wrap(value, width=LINE_COLUMNS):
                printer.textln(line.rjust(LINE_COLUMNS))

    printer.set(bold=False)
    printer.print_and_feed(2)


def open_printer(args):
    """Open the selected hardware connection."""
    if args.transport == "usb":
        usb_args = {}
        if args.bus is not None and args.address is not None:
            usb_args = {
                "bus": args.bus,
                "address": args.address,
                "custom_match": lambda device: any(
                    interface.bInterfaceClass == 0x07
                    for configuration in device
                    for interface in configuration
                ),
            }
        printer = Usb(
            idVendor=args.vendor_id,
            idProduct=args.product_id,
            usb_args=usb_args,
            timeout=5000,
        )
    elif args.transport == "serial":
        printer = Serial(
            devfile=args.device,
            baudrate=args.baudrate,
            timeout=5,
        )
    else:
        printer = Network(
            host=args.host,
            port=args.port,
            timeout=5,
        )

    printer.open()
    return printer


def main():
    parser = argparse.ArgumentParser(description="Print an ESC/POS Z-report")
    parser.add_argument("--report", required=True, help="Z-report JSON with business, number, and rows")

    transports = parser.add_subparsers(dest="transport", required=True)

    transports.add_parser("dummy")

    usb = transports.add_parser("usb")
    usb.add_argument("vendor_id", type=lambda value: int(value, 0))
    usb.add_argument("product_id", type=lambda value: int(value, 0))
    usb.add_argument("--bus", type=int)
    usb.add_argument("--address", type=int)

    serial = transports.add_parser("serial")
    serial.add_argument("device")
    serial.add_argument("--baudrate", type=int, required=True)

    network = transports.add_parser("network")
    network.add_argument("host")
    network.add_argument("--port", type=int, default=9100)

    args = parser.parse_args()
    if args.transport == "usb" and (args.bus is None) != (args.address is None):
        parser.error("--bus and --address must be supplied together")
    report = json.loads(args.report)

    if args.transport == "dummy":
        from preview import write_preview

        printer = Dummy()
        print_z_report(printer, report)
        write_preview(printer.output, sys.stdout.buffer)
        return

    printer = open_printer(args)
    try:
        print_z_report(printer, report)
    finally:
        printer.close()


if __name__ == "__main__":
    main()
