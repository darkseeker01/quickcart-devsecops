"""Seed ~20 demo products. Idempotent (skips existing SKUs). Usage: python -m app.seed"""

import logging
import sys
from decimal import Decimal

from sqlalchemy import select

from app.common.logging import setup_logging
from app.dependencies import database, settings
from app.models import Product

logger = logging.getLogger("seed")

PRODUCTS = [
    ("QC-001", "Wireless Mouse", "Ergonomic 2.4GHz mouse", "24.99", 150),
    ("QC-002", "Mechanical Keyboard", "Hot-swappable, brown switches", "89.00", 80),
    ("QC-003", "USB-C Hub", "7-in-1 hub with HDMI", "39.50", 120),
    ("QC-004", "27in Monitor", "1440p IPS, 144Hz", "299.99", 40),
    ("QC-005", "Laptop Stand", "Aluminium, adjustable", "34.00", 90),
    ("QC-006", "Noise-Cancelling Headphones", "Over-ear, 30h battery", "199.00", 60),
    ("QC-007", "Webcam 1080p", "With privacy shutter", "49.99", 100),
    ("QC-008", "Desk Lamp", "LED, dimmable", "27.25", 75),
    ("QC-009", "Portable SSD 1TB", "USB 3.2 Gen 2", "109.00", 70),
    ("QC-010", "Ethernet Cable 3m", "Cat 6", "7.99", 500),
    ("QC-011", "Bluetooth Speaker", "Waterproof", "59.90", 85),
    ("QC-012", "Phone Charger 65W", "GaN, dual port", "44.00", 140),
    ("QC-013", "Mouse Pad XL", "Stitched edges", "15.00", 200),
    ("QC-014", "Microphone", "USB condenser mic", "79.00", 45),
    ("QC-015", "Graphics Tablet", "10x6 inch", "69.99", 30),
    ("QC-016", "Smart Plug", "Wi-Fi, energy monitoring", "18.50", 160),
    ("QC-017", "Power Bank 20000mAh", "PD fast charging", "49.00", 110),
    ("QC-018", "HDMI Cable 2m", "4K 60Hz", "9.99", 300),
    ("QC-019", "Office Chair", "Mesh back, lumbar support", "249.00", 20),
    ("QC-020", "Limited Edition Mug", "Only a few left", "12.00", 3),
]


def main() -> int:
    setup_logging(settings.service_name, settings.log_level)
    created = 0
    with database.SessionLocal() as db:
        existing = set(db.scalars(select(Product.sku)).all())
        for sku, name, description, price, stock in PRODUCTS:
            if sku in existing:
                continue
            db.add(Product(sku=sku, name=name, description=description, price=Decimal(price), stock=stock))
            created += 1
        db.commit()
    logger.info("products seeded", extra={"created": created, "total_defined": len(PRODUCTS)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
