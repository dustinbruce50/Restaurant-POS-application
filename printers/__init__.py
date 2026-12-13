import json
import logging
import sys
from escpos.printer import Usb, Network, Serial
from escpos.printer import Dummy
from serial.tools import list_ports
from zeroconf import Zeroconf, ServiceBrowser, ServiceListener, ZeroconfServiceTypes
import usb.core
import time

logger = logging.getLogger(__name__)




class BrowserListener(ServiceListener):
    """
    This class listens for network printers using Zeroconf and keeps track of discovered printers.
    Used in Network Discovery
    """

    def __init__(self):
        self.printers = {}

    def add_service(self, zc, service_type, name):
        info = zc.get_service_info(service_type, name)

        if info:
            self.printers[name] = {
                "name": name,
                "serviceType": service_type,
                "addresses": info.parsed_addresses(),
                "port": info.port
            }

    def remove_service(self, zc, service_type, name):
        self.printers.pop(name, None)

    def update_service(self, zc, service_type, name):
        self.add_service(zc, service_type, name)

"""
these are the service types that we will look for when searching for network printers.
_pdl-datastream: raw data stream, raw print
_ipp: Internet Printing Protocol, used for printing over local network
_ipps: Internet Printing Protocol Secure, _ipp over TLS
_printer: generic printer service, used for discovering printers on the network
Used in Network Discovery
"""
service_types = [
    "_pdl-datastream._tcp.local.",
    "_ipp._tcp.local.",
    "_ipps._tcp.local.",
    "_printer._tcp.local.",

]

def is_printer(device):
    """
    Checks if any of the interfaces have a class of 0x07, which is the class code for 
    printers. If any interface has this class code, the function returns True, 
    indicating that the device is a printer. Otherwise, it returns False.
    Used for USB Discovery
    Windows USB discovery requires a compatible PyUSB backend such as libusb.
    """
    return any(
        interface.bInterfaceClass == 0x07
        for configuration in device
        for interface in configuration
    )


def find_network_printers():
    """
    Creates a zeroconf instance, a BrowserListener instance, and a ServiceBrowser instance. 
    The ServiceBrowser is used to discover network printers of the specified service types. 
    The function waits for 20 seconds to allow time for discovery, then cancels the browser
    and closes the zeroconf instance. Finally, it returns a list of discovered printers.
    Used for Network Discovery
    """
    zc = Zeroconf()
    listener = BrowserListener()
    browser = ServiceBrowser(
        zc=zc,
        type_=service_types,
        listener=listener,        
    )   

    try:
        time.sleep(20)
    finally:
        browser.cancel()
        zc.close()
    
    return list(listener.printers.values())


def find_serial_printers():
    """
    Iterates through all available serial ports and checks if the port has a valid device, 
    vendor ID (vid), and product ID (pid).
    Used in Serial Discovery
    Windows serial ports use COM names.
    """
    local = []
    for port in list_ports.comports():
        
        if port.device and port.vid is not None and port.pid is not None:
            local.append(port)
    return local


def discover_printers():
    """runs the discovery for network, USB, and serial printers 
    and returns the results"""
    network_printer_candidates = []
    usb_devices = []
    serial_devices = []

    """
    Run the discovery for network printers
    """
    network_printer_candidates = find_network_printers()

    """
    Run the discovery for USB printers
    """
    usb_devices = list(usb.core.find(find_all=True, custom_match=is_printer))

    """
    Run the discovery for serial printers
    """
    serial_devices = find_serial_printers()
    logger.info(
        "Printer discovery finished: usb=%d serial=%d network=%d",
        len(usb_devices), len(serial_devices), len(network_printer_candidates),
    )
    return network_printer_candidates, usb_devices, serial_devices


def printer_candidates():
    """Return JSON-compatible entries for the receipt printer selector."""
    network, usb_devices, serial_devices = discover_printers()
    return [
        *(
            {
                "id": f"usb:{device.bus}:{device.address}:{device.idVendor:04x}:{device.idProduct:04x}",
                "label": f"USB printer ({device.idVendor:04x}:{device.idProduct:04x})",
                "kind": "usb",
            }
            for device in usb_devices
            if device.bus is not None and device.address is not None
        ),
        *(
            {
                "id": f"serial:{port.device}",
                "label": f"{port.description} ({port.device})",
                "kind": "serial",
            }
            for port in serial_devices
        ),
        *(
            {
                "id": f"network:{printer['name']}",
                "label": printer["name"],
                "kind": "network",
                "serviceType": printer["serviceType"],
            }
            for printer in network
        ),
    ]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    # stdout carries the JSON consumed by the print API.
    json.dump({"printers": printer_candidates()}, sys.stdout)
