"""Cache TTL per /dewu/* endpoint, keyed on the validated parameters."""
from datetime import timedelta

# Search/category rows and their prices move with the marketplace inventory.
LISTING_CACHE = timedelta(minutes=30)
# Product details carry live variant prices and availability.
PRODUCT_CACHE = timedelta(minutes=30)
# Review pages change only when a buyer adds a review.
REVIEWS_CACHE = timedelta(hours=6)
