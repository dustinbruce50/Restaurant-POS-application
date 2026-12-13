from escpos.printer import Dummy as DummyPrinter

from preview import main


if __name__ == "__main__":
    main(DummyPrinter())
