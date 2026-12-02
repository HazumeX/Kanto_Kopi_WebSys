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
        # E-Wallet without provider or reference must be rejected
        self.client.post(reverse('pos'), {
            'items': payload, 'customer_name': 'Walk-in',
            'order_type': Order.OrderType.TAKE_OUT,
            'payment_method': Order.PaymentMethod.EWALLET,
        })
        self.assertEqual(Order.objects.count(), 0)

        # E-Wallet with provider (Maya) + reference number succeeds and appears in Sales & Receipt
        res = self.client.post(reverse('pos'), {
            'items': payload, 'customer_name': 'Walk-in',
            'order_type': Order.OrderType.TAKE_OUT,
            'payment_method': Order.PaymentMethod.EWALLET,
            'ewallet_provider': Order.EWalletProvider.MAYA,
            'payment_reference': 'MYA-99887766',
        })
        self.assertEqual(res.status_code, 302)
        order = Order.objects.get()
        self.assertEqual(order.status, Order.Status.COMPLETED)
        self.assertEqual(order.payment_method, Order.PaymentMethod.EWALLET)
        self.assertEqual(order.ewallet_provider, Order.EWalletProvider.MAYA)
        self.assertEqual(order.payment_reference, 'MYA-99887766')
        self.assertEqual(order.total_amount, Decimal('405.00'))
        self.americano.refresh_from_db()
        self.burger.refresh_from_db()
        self.assertEqual(self.americano.stock_quantity, 9)
        self.assertEqual(self.burger.stock_quantity, 3)

        # Verify reference number shows in Transaction History (Sales) and Receipt
        self.client.force_login(self.admin)
        sales_res = self.client.get(reverse('sales') + '?q=MYA-99887766')
        self.assertContains(sales_res, 'E-Wallet (Maya)')
        self.assertContains(sales_res, 'MYA-99887766')
        receipt_res = self.client.get(reverse('receipt', args=[order.code]))
        self.assertContains(receipt_res, 'E-Wallet (Maya)')
        self.assertContains(receipt_res, 'MYA-99887766')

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

    def test_multi_tab_simultaneous_accounts_and_customer_isolation(self):
        from urllib.parse import parse_qs, urlsplit

        # Tab 1 logs in as Admin
        res1 = self.client.post(reverse('login'), {'username': 'admin_test', 'password': 'pass1234'})
        self.assertEqual(res1.status_code, 302)
        tab1 = parse_qs(urlsplit(res1['Location']).query)['_tab'][0]

        # Opening /login/ in Tab 2 while Tab 1 is logged in MUST show login form (never auto-redirect)
        login_page = self.client.get(reverse('login'))
        self.assertEqual(login_page.status_code, 200)
        self.assertContains(login_page, 'Sign In')

        # Customer view ALWAYS shows "Staff Sign In" (never auto-jumps to Admin portal)
        menu_res = self.client.get(reverse('menu'))
        self.assertEqual(menu_res.status_code, 200)
        self.assertContains(menu_res, 'Staff Sign In')
        self.assertNotContains(menu_res, '>Portal<')

        # Accessing /portal/ in a fresh tab without _tab redirects to login
        fresh_portal = self.client.get(reverse('dashboard'))
        self.assertEqual(fresh_portal.status_code, 302)
        self.assertIn('/login/', fresh_portal['Location'])

        # Tab 2 logs in as Employee in the SAME browser session
        res2 = self.client.post(reverse('login'), {'username': 'staff_test', 'password': 'pass1234'})
        self.assertEqual(res2.status_code, 302)
        tab2 = parse_qs(urlsplit(res2['Location']).query)['_tab'][0]
        self.assertNotEqual(tab1, tab2)

        # Both tabs keep their own distinct account ownership simultaneously!
        admin_dash = self.client.get(f"{reverse('dashboard')}?_tab={tab1}")
        staff_dash = self.client.get(f"{reverse('dashboard')}?_tab={tab2}")
        self.assertContains(admin_dash, 'ADMIN USER')
        self.assertContains(admin_dash, 'Control Hub Overview')
        self.assertContains(staff_dash, 'BARISTA ONE')
        self.assertContains(staff_dash, 'Shift &amp; Counter Dashboard')

        # Admin tab can open Sales; Employee tab is blocked and stays on its own tab
        self.assertEqual(self.client.get(f"{reverse('sales')}?_tab={tab1}").status_code, 200)
        blocked = self.client.get(f"{reverse('sales')}?_tab={tab2}")
        self.assertEqual(blocked.status_code, 302)
        self.assertEqual(blocked['Location'], f"{reverse('dashboard')}?_tab={tab2}")

        # Logging out Tab 2 ONLY logs out Employee; Tab 1 Admin remains signed in
        self.client.post(reverse('logout'), {'_tab': tab2})
        self.assertEqual(self.client.get(f"{reverse('dashboard')}?_tab={tab2}").status_code, 302)
        self.assertEqual(self.client.get(f"{reverse('dashboard')}?_tab={tab1}").status_code, 200)

