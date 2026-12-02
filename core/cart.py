"""Session-backed shopping cart.

Only product IDs and quantities are stored in the session; names and prices
are always read fresh from the database so a price change is reflected
immediately and nobody can tamper with prices via the session.
"""
from decimal import Decimal

from .models import Product

SESSION_KEY = 'cart'


class Cart:
    def __init__(self, request):
        self.session = request.session
        raw = self.session.get(SESSION_KEY) or {}
        # Migrate any legacy {'id': {'quantity': n}} shape to {'id': n}
        self.data = {str(k): int(v['quantity'] if isinstance(v, dict) else v) for k, v in raw.items()}

    # -- persistence --------------------------------------------------------
    def _save(self):
        self.session[SESSION_KEY] = self.data
        self.session.modified = True

    # -- mutations ----------------------------------------------------------
    def quantity_of(self, product_id):
        return self.data.get(str(product_id), 0)

    def add(self, product, quantity=1):
        """Add ``quantity`` units. Returns (ok, message)."""
        quantity = max(int(quantity), 1)
        if not product.is_available or product.stock_quantity == 0:
            return False, f'{product.name} is sold out right now.'
        new_total = self.quantity_of(product.pk) + quantity
        if new_total > product.stock_quantity:
            left = product.stock_quantity - self.quantity_of(product.pk)
            if left <= 0:
                return False, f'You already have all {product.stock_quantity} available {product.name} in your cart.'
            return False, f'Only {left} more {product.name} available.'
        self.data[str(product.pk)] = new_total
        self._save()
        return True, f'Added {quantity}× {product.name} to your cart.'

    def set(self, product, quantity):
        quantity = int(quantity)
        if quantity <= 0:
            self.remove(product.pk)
            return True, f'Removed {product.name} from your cart.'
        if quantity > product.stock_quantity:
            return False, f'Only {product.stock_quantity} {product.name} available.'
        self.data[str(product.pk)] = quantity
        self._save()
        return True, 'Cart updated.'

    def remove(self, product_id):
        self.data.pop(str(product_id), None)
        self._save()

    def clear(self):
        self.data = {}
        self._save()

    # -- reading ------------------------------------------------------------
    def lines(self):
        """Return a list of dicts with the live product, quantity and subtotal.

        Products that were deleted since being added are silently dropped.
        """
        products = Product.objects.in_bulk([int(pk) for pk in self.data])
        lines, stale = [], []
        for pk, qty in self.data.items():
            product = products.get(int(pk))
            if product is None:
                stale.append(pk)
                continue
            lines.append({
                'product': product,
                'quantity': qty,
                'subtotal': product.price * qty,
                'exceeds_stock': qty > product.stock_quantity or not product.is_available,
            })
        if stale:
            for pk in stale:
                self.data.pop(pk, None)
            self._save()
        return lines

    def total(self, lines=None):
        lines = self.lines() if lines is None else lines
        return sum((line['subtotal'] for line in lines), Decimal('0'))

    @property
    def count(self):
        return sum(self.data.values())

    def __len__(self):
        return len(self.data)
