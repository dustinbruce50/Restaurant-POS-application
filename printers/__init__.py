from escpos.printer import Usb, Network, Serial
from escpos.printer import Dummy
from serial.tools import list_ports
from zeroconf import Zeroconf, ServiceBrowser, ServiceListener, ZeroconfServiceTypes
import usb.core
import time




class BrowserListener(ServiceListener):
    """
    This class listens for network printers using Zeroconf and keeps track of discovered printers.
    Used in Network Discovery
    """

    def __init__(self):
        self.printers = {}

    def add_service(self, zc, service_type, name):
        print(f"Discovered printer: {name}")
        info = zc.get_service_info(service_type, name)

        if info:
            self.printers[name] = {
                "name": name,
                "addresses": info.parsed_addresses(),
                "port": info.port
            }

    def remove_service(self, zc, service_type, name):
        print(f"Printer removed: {name}")
        self.printers.pop(name, None)

    def update_service(self, zc, service_type, name):
        print(f"Printer updated: {name}")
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
    The function waits for 60 seconds to allow time for discovery, then cancels the browser 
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
    """
    local = []
    for port in list_ports.comports():
        
        if port.device and port.vid is not None and port.pid is not None:
            print(f"VID: {port.vid:04x}, PID: {port.pid:04x}")
            print(f"Device: {port.device}, Description: {port.description}, HWID: {port.hwid}")
            local.append(port)
    return local


def discover_printers():
    """runs the discovery for network, USB, and serial printers 
    and prints and returns the results"""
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
    """
    Print results
    """
    print(f"Found {len(usb_devices)} USB printers")
    print(f"Found {len(serial_devices)} serial printers")
    print(f"Found {len(network_printer_candidates)} network printers")


    return network_printer_candidates, usb_devices, serial_devices

if __name__ == "__main__":
    discover_printers()