"""Populate the database with realistic Kanto Coffee demo data (idempotent)."""
import shutil
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import (Category, Order, OrderItem, Product, StaffSchedule, StockMovement,
                         UserProfile)

SEED_DIR = Path(__file__).resolve().parents[2] / 'seed_images'

PRODUCTS = [
    # --- 8 Iced Coffees ---
    (
        'Iced Coffees', 'Americano', Decimal('105.00'), 28, 10, True,
        'drink_americano.png',
        'Crafted by diluting dark, full-bodied espresso with chilled water over crystal ice. '
        'Bold earthy aroma with subtle dark chocolate undertones for a crisp, clean brew.',
    ),
    (
        'Iced Coffees', 'Matcha Latte', Decimal('105.00'), 14, 10, True,
        'drink_matcha.png',
        'Ceremonial-grade Japanese green tea whisked smooth and layered over creamy cold milk '
        'for a velvety finish and balanced natural sweetness.',
    ),
    (
        'Iced Coffees', 'Hazelnut', Decimal('100.00'), 30, 10, False,
        'drink_hazelnut.png',
        'Bold espresso and cold milk infused with the comforting, nutty sweetness of toasted hazelnut.',
    ),
    (
        'Iced Coffees', 'Salted Caramel', Decimal('100.00'), 42, 10, True,
        'drink_salted_caramel.png',
        'Velvety iced latte elevated by rich golden caramel and a pinch of fine sea salt '
        'that amplifies the roasted coffee notes.',
    ),
    (
        'Iced Coffees', 'Spanish Latte', Decimal('115.00'), 24, 10, True,
        'drink_spanish_latte.png',
        'Double-shot espresso shaken over ice with sweetened condensed and fresh milk for a rich, silky cup.',
    ),
    (
        'Iced Coffees', 'Iced Mocha', Decimal('115.00'), 26, 10, False,
        'drink_mocha.png',
        'Dark roasted espresso swirled with velvety Dutch cocoa and chilled milk over ice for a decadent chocolate-coffee blend.',
    ),
    (
        'Iced Coffees', 'Caramel Macchiato', Decimal('120.00'), 22, 10, True,
        'drink_caramel_macchiato.png',
        'Layered cold milk and vanilla topped with bold espresso and a glossy golden caramel finish.',
    ),
    (
        'Iced Coffees', 'Ube Latte', Decimal('125.00'), 18, 10, False,
        'drink_ube_latte.png',
        'A Kanto Coffee house favorite blending creamy Filipino ube halaya with chilled milk and smooth espresso.',
    ),

    # --- 8 Food Items ---
    (
        'Food', 'Burger', Decimal('150.00'), 16, 10, True,
        'food_burger.png',
        'Juicy 100% pure beef patty seared to perfection in a toasted brioche bun with aged cheddar, '
        'crisp lettuce, vine-ripened tomatoes, and our signature house sauce.',
    ),
    (
        'Food', 'Fries', Decimal('65.00'), 49, 10, True,
        'food_fries.png',
        'Golden, crisp hand-cut fries tossed with light sea salt and served piping hot in our signature cup.',
    ),
    (
        'Food', 'Chicken Fillet', Decimal('75.00'), 40, 10, False,
        'food_chicken_fillet.png',
        'Tender crispy-coated chicken fillet strips served warm with Kanto house dipping sauce.',
    ),
    (
        'Food', 'Beef Shawarma', Decimal('99.00'), 29, 10, False,
        'food_beef_shawarma.png',
        'Spiced tender beef strips wrapped in warm flatbread with crisp vegetables and creamy garlic sauce.',
    ),
    (
        'Food', 'Clubhouse Sandwich', Decimal('135.00'), 20, 10, True,
        'food_clubhouse.png',
        'Triple-decker toasted brioche layered with grilled chicken, farm egg, melted cheddar, fresh lettuce, and ripe tomatoes.',
    ),
    (
        'Food', 'Carbonara Pasta', Decimal('145.00'), 18, 10, True,
        'food_carbonara.png',
        'Al dente fettuccine tossed in a rich parmesan cream sauce, finished with crispy smoky bacon bits and cracked black pepper.',
    ),
    (
        'Food', 'Loaded Basket Fries', Decimal('110.00'), 25, 10, False,
        'food_loaded_fries.png',
        'A generous sharing basket of seasoned golden fries topped with savory house glaze and herbs.',
    ),
    (
        'Food', 'Spicy Arrabbiata Pasta', Decimal('140.00'), 15, 10, False,
        'food_spicy_pasta.png',
        'Savory slow-simmered roasted tomato sauce with garlic, chili flakes, parmesan, and fresh herbs over warm pasta.',
    ),
]


class Command(BaseCommand):
    help = 'Seeds Kanto Coffee with demo users, menu items, schedules, and sample orders.'

    def handle(self, *args, **options):
        admin = self._ensure_user('admin', 'admin123', 'AJ', 'Cruz', 'admin@kanto.coffee',
                                  UserProfile.Role.ADMIN, 'Store Manager', superuser=True)
        justine = self._ensure_user('justine', 'staff123', 'Justine', 'Reyes', 'justine@kanto.coffee',
                                    UserProfile.Role.EMPLOYEE, 'Head Barista')
        eduardo = self._ensure_user('eduardo', 'staff123', 'Eduardo', 'Santos', 'eduardo@kanto.coffee',
                                    UserProfile.Role.EMPLOYEE, 'Cashier / Kitchen')

        cat_coffee, _ = Category.objects.get_or_create(
            name='Iced Coffees', defaults={'headline': 'NEED COFFEE?', 'sort_order': 1})
        cat_food, _ = Category.objects.get_or_create(
            name='Food', defaults={'headline': 'HUNGRY?', 'sort_order': 2})
        categories = {'Iced Coffees': cat_coffee, 'Food': cat_food}

        media_products = Path(settings.MEDIA_ROOT) / 'products'
        media_products.mkdir(parents=True, exist_ok=True)

        products_by_name = {}
        for cat_name, name, price, stock, threshold, best, img_name, desc in PRODUCTS:
            rel_img = ''
            src = SEED_DIR / img_name
            if src.exists():
                dst = media_products / img_name
                shutil.copy2(src, dst)
                rel_img = f'products/{img_name}'

            product, created = Product.objects.get_or_create(
                name=name,
                defaults={
                    'category': categories[cat_name],
                    'description': desc,
                    'price': price,
                    'stock_quantity': stock,
                    'low_stock_threshold': threshold,
                    'is_bestseller': best,
                    'image': rel_img,
                },
            )
            if not created and rel_img and product.image.name != rel_img:
                product.image = rel_img
                if not product.description:
                    product.description = desc
                product.save(update_fields=['image', 'description', 'updated_at'])
            if created and stock:
                StockMovement.objects.create(
                    product=product, change=stock, balance=stock,
                    reason=StockMovement.Reason.INITIAL, user=admin, note='Initial seed stock',
                )
            products_by_name[name] = product

        # Seed weekly shifts (Mon–Sun of current week)
        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday())
        roster = [
            (justine, 'Barista', 0, StaffSchedule.Shift.OPENING, 'Espresso dial-in'),
            (eduardo, 'Cashier', 0, StaffSchedule.Shift.CLOSING, 'Counter & inventory count'),
            (justine, 'Barista', 1, StaffSchedule.Shift.OPENING, ''),
            (eduardo, 'Kitchen', 1, StaffSchedule.Shift.MID, 'Lunch rush prep'),
            (admin, 'Supervisor', 2, StaffSchedule.Shift.MID, 'Supplier delivery'),
            (justine, 'Barista', 2, StaffSchedule.Shift.OPENING, ''),
            (eduardo, 'Cashier', 3, StaffSchedule.Shift.CLOSING, ''),
            (justine, 'Barista', 4, StaffSchedule.Shift.OPENING, 'Weekend prep'),
            (eduardo, 'Cashier', 4, StaffSchedule.Shift.CLOSING, ''),
            (justine, 'Head Barista', 5, StaffSchedule.Shift.MID, 'Saturday peak'),
            (eduardo, 'Cashier', 6, StaffSchedule.Shift.OPENING, 'Sunday opening'),
        ]
        for staff, role, offset, shift, notes in roster:
            StaffSchedule.objects.get_or_create(
                staff=staff, date=monday + timedelta(days=offset), shift=shift,
                defaults={'role': role, 'notes': notes},
            )

        # Seed sample orders only if no orders exist yet
        if not Order.objects.exists():
            now = timezone.now()
            samples = [
                # (days_ago, hour, customer, source, method, provider, ref, items)
                (6, 9, 'Carla M.', Order.Source.COUNTER, Order.PaymentMethod.CASH, '', '', [('Americano', 2), ('Fries', 1)]),
                (5, 11, 'Paolo D.', Order.Source.ONLINE, Order.PaymentMethod.EWALLET, Order.EWalletProvider.GCASH, '9012847561023', [('Spanish Latte', 2), ('Burger', 1)]),
                (4, 14, 'Mikaela R.', Order.Source.COUNTER, Order.PaymentMethod.CASH, '', '', [('Salted Caramel', 1), ('Beef Shawarma', 2)]),
                (3, 10, 'Table 2', Order.Source.ONLINE, Order.PaymentMethod.EWALLET, Order.EWalletProvider.MAYA, 'MYA-883412095', [('Matcha Latte', 2), ('Chicken Fillet', 2)]),
                (2, 16, 'Marco V.', Order.Source.COUNTER, Order.PaymentMethod.CARD, '', '', [('Burger', 2), ('Americano', 2), ('Fries', 2)]),
                (1, 9, 'Bea S.', Order.Source.ONLINE, Order.PaymentMethod.CASH, '', '', [('Hazelnut', 2), ('Fries', 1)]),
                (1, 15, 'Walk-in Customer', Order.Source.COUNTER, Order.PaymentMethod.EWALLET, Order.EWalletProvider.GOTYME, 'GT-44901288', [('Spanish Latte', 3), ('Burger', 1)]),
                (0, 9, 'Table 4 – Bianca', Order.Source.ONLINE, Order.PaymentMethod.EWALLET, Order.EWalletProvider.GCASH, '9014552098711', [('Americano', 1), ('Matcha Latte', 1), ('Fries', 1)]),
                (0, 11, 'Walk-in Customer', Order.Source.COUNTER, Order.PaymentMethod.CASH, '', '', [('Salted Caramel', 2), ('Chicken Fillet', 1)]),
            ]
            for days_ago, hour, cust, source, method, provider, ref, items in samples:
                ts = (now - timedelta(days=days_ago)).replace(hour=hour, minute=15, second=0, microsecond=0)
                if ts > now:
                    ts = now - timedelta(minutes=30)
                total = sum(products_by_name[n].price * q for n, q in items)
                order = Order.objects.create(
                    customer_name=cust, source=source, status=Order.Status.COMPLETED,
                    total_amount=total, payment_method=method,
                    ewallet_provider=provider, payment_reference=ref,
                    amount_tendered=total if method == Order.PaymentMethod.CASH else None,
                    handled_by=justine if source == Order.Source.ONLINE else eduardo,
                    confirmed_at=ts, completed_at=ts,
                )
                Order.objects.filter(pk=order.pk).update(created_at=ts)
                for n, q in items:
                    p = products_by_name[n]
                    OrderItem.objects.create(order=order, product=p, product_name=p.name, quantity=q, price=p.price)

            # One Pending & one Confirmed order so the staff queue looks live immediately
            pending = Order.objects.create(
                customer_name='Table 3 – Rafael', source=Order.Source.ONLINE,
                order_type=Order.OrderType.DINE_IN, notes='Less ice on the Spanish Latte',
                status=Order.Status.PENDING,
                total_amount=products_by_name['Spanish Latte'].price + products_by_name['Burger'].price,
            )
            for n in ('Spanish Latte', 'Burger'):
                p = products_by_name[n]
                OrderItem.objects.create(order=pending, product=p, product_name=p.name, quantity=1, price=p.price)

            confirmed = Order.objects.create(
                customer_name='Sofia – Takeout', source=Order.Source.ONLINE,
                order_type=Order.OrderType.TAKE_OUT, status=Order.Status.CONFIRMED,
                confirmed_at=now - timedelta(minutes=4), handled_by=justine,
                total_amount=products_by_name['Americano'].price * 2 + products_by_name['Fries'].price,
            )
            for n, q in (('Americano', 2), ('Fries', 1)):
                p = products_by_name[n]
                OrderItem.objects.create(order=confirmed, product=p, product_name=p.name, quantity=q, price=p.price)

        self.stdout.write(self.style.SUCCESS(
            'Kanto Coffee seeded! Accounts -> admin / admin123 (Admin), justine / staff123 (Employee), eduardo / staff123 (Employee)'
        ))

    def _ensure_user(self, username, password, first, last, email, role, position, superuser=False):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'first_name': first, 'last_name': last, 'email': email,
                      'is_staff': superuser, 'is_superuser': superuser},
        )
        if created:
            user.set_password(password)
            user.save()
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = role
        profile.position = position
        profile.save()
        return user
