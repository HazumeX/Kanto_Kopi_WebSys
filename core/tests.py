import json
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Category, Order, Product, SalesResetLog, StaffSchedule, StockMovement, UserProfile


class KantoWebSysTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin_test', 'a@kanto.coffee', 'pass1234',
                                                   first_name='Admin', last_name='User')
        self.staff = User.objects.create_user('staff_test', 's@kanto.coffee', 'pass1234',
                                              first_name='Barista', last_name='One')
        self.staff.profile.role = UserProfile.Role.EMPLOYEE
        self.staff.profile.save()

        self.coffee = Category.objects.create(name='Iced Coffees', headline='NEED COFFEE?', sort_order=1)
        self.food = Category.objects.create(name='Food', headline='HUNGRY?', sort_order=2)
        self.americano = Product.objects.create(
            category=self.coffee, name='Americano', price=Decimal('105.00'),
            stock_quantity=10, low_stock_threshold=3, is_bestseller=True,
        )
        self.burger = Product.objects.create(
            category=self.food, name='Burger', price=Decimal('150.00'),
            stock_quantity=5, low_stock_threshold=2,
        )

    def test_customer_menu_cart_and_order_lifecycle(self):
        # Browse menu
        res = self.client.get(reverse('menu'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Americano')

        # AJAX add to cart + stock validation
        res = self.client.post(reverse('cart_add', args=[self.americano.pk]), {'quantity': 2},
                               HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['cart_count'], 2)

        res = self.client.post(reverse('cart_add', args=[self.americano.pk]), {'quantity': 50},
                               HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(res.status_code, 400)

        # Checkout creates Pending order & clears cart
        res = self.client.post(reverse('checkout'), {
            'customer_name': 'Table 5', 'order_type': Order.OrderType.DINE_IN, 'notes': 'Less ice',
        })
        order = Order.objects.get()
        self.assertRedirects(res, order.get_absolute_url())
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.total_amount, Decimal('210.00'))

        # Status JSON endpoint
        res = self.client.get(reverse('order_status_json', args=[order.code]))
        self.assertEqual(res.json()['status'], 'Pending')

        # Staff confirms & completes payment -> deducts stock & logs StockMovement
        self.client.force_login(self.staff)
        self.client.post(reverse('order_confirm', args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)

        complete_res = self.client.post(reverse('order_complete', args=[order.pk]), {
            'payment_method': Order.PaymentMethod.CASH, 'amount_tendered': '300.00',
        })
        order.refresh_from_db()
        self.americano.refresh_from_db()
        self.assertEqual(order.status, Order.Status.COMPLETED)
        self.assertEqual(order.change_due, Decimal('90.00'))
        self.assertEqual(self.americano.stock_quantity, 8)
        self.assertEqual(StockMovement.objects.filter(product=self.americano, reason=StockMovement.Reason.SALE).count(), 1)

        # Staff is prompted to print receipt or skip
        self.assertRedirects(complete_res, f"{reverse('orders')}?paid={order.code}")
        board_res = self.client.get(f"{reverse('orders')}?paid={order.code}")
        self.assertContains(board_res, 'Print Receipt?')
        self.assertContains(board_res, 'Yes, Print Receipt')
        self.assertContains(board_res, 'No, Skip')

        # Staff receipt renders and routes back to Orders Queue (never admin-only Sales for employees)
        res = self.client.get(reverse('receipt', args=[order.code]) + '?next=' + reverse('sales'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Table 5')
        self.assertContains(res, 'Back to Orders Queue')
        self.assertNotContains(res, 'Back to Portal')

        # Customer view no longer exposes receipt printing, and anonymous access to receipt redirects to login
        self.client.logout()
        status_res = self.client.get(reverse('order_status', args=[order.code]))
        self.assertEqual(status_res.status_code, 200)
        self.assertNotContains(status_res, 'Print Receipt')
        self.assertEqual(self.client.get(reverse('receipt', args=[order.code])).status_code, 302)

    def test_counter_pos_and_role_permissions(self):
        # Employee can use POS & dashboard, but is blocked from admin pages
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)
        self.assertRedirects(self.client.get(reverse('inventory')), reverse('dashboard'))
        self.assertRedirects(self.client.get(reverse('sales')), reverse('dashboard'))
        self.assertRedirects(self.client.get(reverse('users')), reverse('dashboard'))

        payload = json.dumps([{'id': self.americano.pk, 'qty': 1}, {'id': self.burger.pk, 'qty': 2}])
        res = self.client.post(reverse('pos'), {
            'items': payload, 'customer_name': 'Walk-in',
            'order_type': Order.OrderType.TAKE_OUT,
            'payment_method': Order.PaymentMethod.GCASH,
        })
        self.assertEqual(res.status_code, 302)
        order = Order.objects.get()
        self.assertEqual(order.status, Order.Status.COMPLETED)
        self.assertEqual(order.total_amount, Decimal('405.00'))
        self.americano.refresh_from_db()
        self.burger.refresh_from_db()
        self.assertEqual(self.americano.stock_quantity, 9)
        self.assertEqual(self.burger.stock_quantity, 3)

    def test_sales_reset_preserves_annual_and_csv_export(self):
        self.client.force_login(self.admin)
        payload = json.dumps([{'id': self.burger.pk, 'qty': 2}])
        self.client.post(reverse('pos'), {'items': payload, 'customer_name': 'Test', 'payment_method': 'CASH'})

        res = self.client.get(reverse('sales'))
        self.assertEqual(res.context['annual_revenue'], Decimal('300.00'))
        self.assertEqual(res.context['period_revenue'], Decimal('300.00'))

        self.client.post(reverse('sales_reset'))
        self.assertEqual(SalesResetLog.objects.count(), 1)

        res = self.client.get(reverse('sales'))
        self.assertEqual(res.context['annual_revenue'], Decimal('300.00'))
        self.assertEqual(res.context['period_revenue'], Decimal('0'))

        csv_res = self.client.get(reverse('sales_export') + '?scope=all')
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn('Burger', csv_res.content.decode('utf-8'))

    def test_admin_pages_and_schedule_uniqueness(self):
        self.client.force_login(self.admin)
        for name in ('dashboard', 'orders', 'pos', 'schedule', 'sales', 'inventory', 'reports', 'users'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, f'Failed GET {name}')

        today = timezone.localdate().isoformat()
        data = {'staff': self.staff.pk, 'role': 'Barista', 'date': today,
                'shift': StaffSchedule.Shift.OPENING, 'notes': 'Open bar'}
        self.client.post(reverse('schedule'), data)
        self.assertEqual(StaffSchedule.objects.count(), 1)
        # Duplicate shift on same date should not create a second record
        res = self.client.post(reverse('schedule'), data)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(StaffSchedule.objects.count(), 1)
