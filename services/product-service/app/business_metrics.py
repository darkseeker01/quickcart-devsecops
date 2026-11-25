from prometheus_client import Counter

PRODUCT_CACHE = Counter("product_cache_requests_total", "Product cache lookups", ["result"])  # hit|miss|error
STOCK_OPERATIONS = Counter("stock_operations_total", "Stock reserve/release operations", ["operation", "result"])
PRODUCTS_CREATED = Counter("products_created_total", "Products created")
