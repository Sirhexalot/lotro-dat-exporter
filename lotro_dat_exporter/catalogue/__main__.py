"""CLI: python -m lotro_dat_exporter.catalogue --export <dir> --output <plugin Data>."""
from .build import main

if __name__ == '__main__':
    raise SystemExit(main() or 0)
