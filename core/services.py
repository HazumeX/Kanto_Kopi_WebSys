"""
Business rules for stock and orders.

Every operation that touches stock runs inside a database transaction and
locks the product rows it changes, so two cashiers completing orders at the
same time can never oversell an item.
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import Order, OrderItem, Product, StockMovement


class StockError(Exception):
    """Raised when a stock change would make the quantity negative."""


class OrderError(Exception):
    """Raised when an order action is not allowed in its current state."""


def adjust_stock(product, change, reason, user=None, note=''):
    """Change a product's stock by ``change`` units and record the movement.

    Must be called inside ``transaction.atomic``.
    """
    locked = Product.objects.select_for_update().get(pk=product.pk)
    new_balance = locked.stock_quantity + change
    if new_balance < 0:
        raise StockError(f'Insufficient stock for {locked.name}. Only {locked.stock_quantity} left.')
    locked.stock_quantity = new_balance
    locked.save(update_fields=['stock_quantity', 'updated_at'])
    StockMovement.objects.create(
        product=locked, change=change, balance=new_balance,
        reason=reason, user=user if user and user.is_authenticated else None, note=note[:200],
    )
    return locked


@transaction.atomic
def set_stock(product, new_quantity, user=None, note=''):
    change = new_quantity - product.stock_quantity
    if change:
        reason = StockMovement.Reason.RESTOCK if change > 0 else StockMovement.Reason.ADJUSTMENT
        adjust_stock(product, change, reason, user, note or 'Edited in product form')


def _deduct_order_stock(order, user):
    for item in order.items.select_related('product'):
        if item.product is None:
            raise OrderError(f'"{item.product_name}" no longer exists in inventory.')
        adjust_stock(item.product, -item.quantity, StockMovement.Reason.SALE, user, note=f'Order {order.number}')


@transaction.atomic
def create_order(lines, *, customer_name, source, order_type=Order.OrderType.DINE_IN, notes='',
                 complete=False, user=None, payment_method='', amount_tendered=None,
                 ewallet_provider='', payment_reference=''):
    """Create an order from ``lines`` – an iterable of ``(product, quantity)``.

    Online orders are created as *Pending*. Counter sales pass ``complete=True``
    which deducts stock immediately and marks the order *Completed*.
    """
    lines = [(p, int(q)) for p, q in lines if int(q) > 0]
    if not lines:
        raise OrderError('The order has no items.')

    for product, qty in lines:
        if not product.is_available:
            raise OrderError(f'{product.name} is currently unavailable.')
        if qty > product.stock_quantity:
            raise StockError(f'Only {product.stock_quantity} left of {product.name}.')

    method = payment_method or Order.PaymentMethod.CASH
    provider = (ewallet_provider or '').strip()
    reference = (payment_reference or '').strip()[:60]
    if complete and method == Order.PaymentMethod.EWALLET:
        if provider not in Order.EWalletProvider.values:
            raise OrderError('Please select a valid e-wallet provider.')
        if not reference:
            raise OrderError('Please enter the e-wallet reference number.')

    order = Order.objects.create(
        customer_name=(customer_name or 'Walk-in Customer').strip()[:100],
        source=source, order_type=order_type, notes=(notes or '').strip()[:255],
    )
    total = Decimal('0')
    for product, qty in lines:
        OrderItem.objects.create(order=order, product=product, product_name=product.name,
                                 quantity=qty, price=product.price)
        total += product.price * qty
    order.total_amount = total

    if complete:
        if method == Order.PaymentMethod.CASH and amount_tendered is not None and amount_tendered < total:
            raise OrderError('Amount tendered is less than the total due.')
        _deduct_order_stock(order, user)
        now = timezone.now()
        order.status = Order.Status.COMPLETED
        order.confirmed_at = order.completed_at = now
        order.handled_by = user
        order.payment_method = method
        order.ewallet_provider = provider if method == Order.PaymentMethod.EWALLET else ''
        order.payment_reference = reference if method == Order.PaymentMethod.EWALLET else ''
        order.amount_tendered = amount_tendered if method == Order.PaymentMethod.CASH else None
    order.save()
    return order


@transaction.atomic
def confirm_order(order, user):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING:
        raise OrderError(f'Order {order.number} is already {order.status.lower()}.')
    order.status = Order.Status.CONFIRMED
    order.confirmed_at = timezone.now()
    order.handled_by = user
    order.save(update_fields=['status', 'confirmed_at', 'handled_by', 'updated_at'])
    return order


@transaction.atomic
def complete_order(order, user, payment_method=Order.PaymentMethod.CASH, amount_tendered=None,
                   ewallet_provider='', payment_reference=''):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if not order.is_open:
        raise OrderError(f'Order {order.number} is already {order.status.lower()}.')
    provider = (ewallet_provider or '').strip()
    reference = (payment_reference or '').strip()[:60]
    if payment_method == Order.PaymentMethod.EWALLET:
        if provider not in Order.EWalletProvider.values:
            raise OrderError('Please select a valid e-wallet provider.')
        if not reference:
            raise OrderError('Please enter the e-wallet reference number.')
    elif payment_method == Order.PaymentMethod.CASH and amount_tendered is not None and amount_tendered < order.total_amount:
        raise OrderError('Amount tendered is less than the total due.')
    _deduct_order_stock(order, user)
    now = timezone.now()
    order.status = Order.Status.COMPLETED
    order.confirmed_at = order.confirmed_at or now
    order.completed_at = now
    order.handled_by = user
    order.payment_method = payment_method
    order.ewallet_provider = provider if payment_method == Order.PaymentMethod.EWALLET else ''
    order.payment_reference = reference if payment_method == Order.PaymentMethod.EWALLET else ''
    order.amount_tendered = amount_tendered if payment_method == Order.PaymentMethod.CASH else None
    order.save()
    return order


@transaction.atomic
def cancel_order(order, user):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if not order.is_open:
        raise OrderError(f'Order {order.number} is already {order.status.lower()}.')
    order.status = Order.Status.CANCELLED
    order.handled_by = user
    order.save(update_fields=['status', 'handled_by', 'updated_at'])
    return order
