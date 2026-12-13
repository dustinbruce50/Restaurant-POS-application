import argparse
import json

from escpos.printer import Network, Serial, Usb

from receipt import print_receipt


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
    parser = argparse.ArgumentParser(description="Print an ESC/POS receipt")
    parser.add_argument("--receipt", required=True, help="Receipt JSON")

    transports = parser.add_subparsers(dest="transport", required=True)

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
    receipt = json.loads(args.receipt)

    printer = open_printer(args)
    try:
        print_receipt(printer, receipt)
    finally:
        printer.close()


if __name__ == "__main__":
    main()
