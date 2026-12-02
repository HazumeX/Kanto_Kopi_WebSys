from django.conf import settings

from .cart import Cart
from .models import Order
from .permissions import is_admin

# (url_name, label, icon, admin_only, extra url names that mark the item active)
NAV_ITEMS = [
    ('dashboard', 'Dashboard', 'home', False, ()),
    ('orders', 'Orders', 'orders', False, ()),
    ('pos', 'Counter POS', 'pos', False, ()),
    ('schedule', 'Schedule', 'schedule', False, ('schedule_edit',)),
    ('sales', 'Sales', 'sales', True, ()),
    ('inventory', 'Inventory', 'inventory', True, ('product_edit', 'product_delete', 'category_edit')),
    ('reports', 'Reports', 'reports', True, ()),
    ('users', 'Users', 'users', True, ('user_edit', 'user_delete')),
]


def kanto(request):
    ctx = {'shop': settings.KANTO}
    user = getattr(request, 'user', None)
    match = getattr(request, 'resolver_match', None)
    current = match.url_name if match else ''

    if user is not None and user.is_authenticated:
        admin = is_admin(user)
        pending = Order.objects.filter(status=Order.Status.PENDING).count()
        ctx.update({
            'is_admin': admin,
            'pending_count': pending,
            'nav_items': [
                {
                    'url_name': name, 'label': label, 'icon': icon,
                    'active': current == name or current in extra,
                    'badge': pending if name == 'orders' and pending else None,
                }
                for name, label, icon, admin_only, extra in NAV_ITEMS
                if admin or not admin_only
            ],
        })

    if hasattr(request, 'session'):
        ctx['cart_count'] = Cart(request).count
    return ctx
