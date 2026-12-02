"""Views for the Kanto Kopi Web System.

Sections
  1. Helpers
  2. Customer menu, cart & order tracking (public)
  3. Authentication
  4. Staff portal – dashboard, order queue, POS, schedule (all staff)
  5. Admin – sales, inventory, reports, users
"""
import csv
import json
import secrets
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import (Count, DecimalField, ExpressionWrapper, F, Max, Prefetch, ProtectedError,
                              Q, Sum)
from django.db.models.functions import ExtractHour, TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from . import services
from .cart import Cart
from .middleware import TAB_SESSION_KEY, append_tab_param
from .forms import (CategoryForm, CheckoutForm, DateRangeForm, PaymentForm, ProductForm, ScheduleForm,
                    StockAdjustForm, UserAccountForm)
from .models import (Category, Order, OrderItem, Product, SalesResetLog, StaffSchedule, StockMovement,
                     UserProfile)
from .permissions import admin_required, is_admin


# =============================================================================
# 1. Helpers
# =============================================================================
LINE_TOTAL = ExpressionWrapper(F('price') * F('quantity'), output_field=DecimalField(max_digits=12, decimal_places=2))
ZERO = Decimal('0')


def wants_json(request):
    return (request.headers.get('x-requested-with') == 'XMLHttpRequest'
            or 'application/json' in request.headers.get('accept', ''))


def to_int(value, default=1, minimum=None):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(number, minimum) if minimum is not None else number


def to_decimal(value):
    if value in (None, ''):
        return None
    try:
        return Decimal(str(value)).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return None


def safe_next(request, fallback):
    nxt = request.POST.get('next') or request.GET.get('next')
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()},
                                               require_https=request.is_secure()):
        return nxt
    return fallback


def completed_orders():
    return Order.objects.filter(status=Order.Status.COMPLETED)


def daily_series(queryset, start, end):
    """Return [{'day': date, 'total': Decimal, 'pct': int}] for every day in range."""
    rows = (queryset.annotate(day=TruncDate('completed_at')).values('day')
            .annotate(total=Sum('total_amount'), count=Count('id')))
    by_day = {r['day']: r for r in rows}
    days, cursor = [], start
    while cursor <= end:
        row = by_day.get(cursor, {})
        days.append({'day': cursor, 'total': row.get('total') or ZERO, 'count': row.get('count') or 0})
        cursor += timedelta(days=1)
    peak = max((d['total'] for d in days), default=ZERO) or Decimal('1')
    for d in days:
        d['pct'] = int((d['total'] / peak) * 100) if d['total'] else 0
    return days


def current_sales_period():
    """Monthly cycle: since the last manual reset, else the current calendar month."""
    now = timezone.localtime()
    last_reset = SalesResetLog.objects.first()
    if last_reset:
        return completed_orders().filter(completed_at__gt=last_reset.reset_at), last_reset
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return completed_orders().filter(completed_at__gte=month_start), None


# =============================================================================
# 2. Customer menu, cart & order tracking
# =============================================================================
@require_GET
def menu(request):
    categories = list(
        Category.objects.prefetch_related(
            Prefetch('products', queryset=Product.objects.filter(is_available=True).order_by('-is_bestseller', 'name'))
        )
    )
    sections = [c for c in categories if c.products.all()]
    for index, category in enumerate(sections):
        category.next_section = sections[(index + 1) % len(sections)] if len(sections) > 1 else None

    cart = Cart(request)
    active_order = None
    codes = request.session.get('my_orders', [])
    if codes:
        active_order = (Order.objects.filter(code__in=codes, status__in=[Order.Status.PENDING, Order.Status.CONFIRMED])
                        .order_by('-created_at').first())
    return render(request, 'core/public/menu.html', {
        'sections': sections,
        'in_cart': cart.data,
        'active_order': active_order,
    })


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    cart = Cart(request)
    ok, message = cart.add(product, to_int(request.POST.get('quantity'), 1, 1))
    if wants_json(request):
        return JsonResponse({'ok': ok, 'message': message, 'cart_count': cart.count,
                             'in_cart': cart.quantity_of(product.pk)}, status=200 if ok else 400)
    (messages.success if ok else messages.error)(request, message)
    return redirect(safe_next(request, reverse('menu')))


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    cart = Cart(request)
    ok, message = cart.set(product, to_int(request.POST.get('quantity'), cart.quantity_of(product.pk)))
    if wants_json(request):
        lines = cart.lines()
        qty = cart.quantity_of(product.pk)
        return JsonResponse({
            'ok': ok, 'message': message, 'cart_count': cart.count, 'quantity': qty,
            'subtotal': f'{product.price * qty:,.2f}', 'total': f'{cart.total(lines):,.2f}',
        }, status=200 if ok else 400)
    if not ok:
        messages.error(request, message)
    return redirect('cart')


@require_POST
def cart_remove(request, product_id):
    cart = Cart(request)
    product = Product.objects.filter(pk=product_id).first()
    cart.remove(product_id)
    if product:
        messages.success(request, f'Removed {product.name} from your cart.')
    return redirect('cart')


def cart_view(request):
    cart = Cart(request)
    lines = cart.lines()
    form = CheckoutForm(initial={'customer_name': request.session.get('customer_name', '')})
    return render(request, 'core/public/cart.html', {
        'lines': lines, 'total': cart.total(lines), 'form': form,
        'has_stock_issue': any(line['exceeds_stock'] for line in lines),
    })


@require_POST
def checkout(request):
    cart = Cart(request)
    lines = cart.lines()
    form = CheckoutForm(request.POST)
    if not lines:
        messages.error(request, 'Your cart is empty.')
        return redirect('menu')
    if not form.is_valid():
        return render(request, 'core/public/cart.html', {
            'lines': lines, 'total': cart.total(lines), 'form': form,
            'has_stock_issue': any(line['exceeds_stock'] for line in lines),
        })
    try:
        order = services.create_order(
            [(line['product'], line['quantity']) for line in lines],
            customer_name=form.cleaned_data['customer_name'],
            order_type=form.cleaned_data['order_type'],
            notes=form.cleaned_data['notes'],
            source=Order.Source.ONLINE,
        )
    except (services.StockError, services.OrderError) as exc:
        messages.error(request, str(exc))
        return redirect('cart')

    cart.clear()
    request.session['customer_name'] = form.cleaned_data['customer_name']
    request.session['my_orders'] = ([order.code] + request.session.get('my_orders', []))[:5]
    messages.success(request, f'Order {order.number} placed! Please wait for staff confirmation.')
    return redirect(order)


def _order_by_code(code):
    return get_object_or_404(Order.objects.prefetch_related('items'), code=code.upper())


def order_status(request, code):
    order = _order_by_code(code)
    return render(request, 'core/public/order_status.html', {'order': order})


@require_GET
def order_status_json(request, code):
    order = get_object_or_404(Order, code=code.upper())
    return JsonResponse({'status': order.status, 'step': order.step,
                         'updated_at': order.updated_at.isoformat()})


@login_required
def receipt(request, code):
    order = _order_by_code(code)
    fallback = reverse('orders')
    back_url = safe_next(request, fallback)
    if back_url.startswith(reverse('sales')) and not is_admin(request.user):
        back_url = fallback

    if back_url.startswith(reverse('pos')):
        back_label = 'Back to Counter POS'
    elif back_url.startswith(reverse('sales')):
        back_label = 'Back to Sales'
    else:
        back_label = 'Back to Orders Queue'

    return render(request, 'core/public/receipt.html', {
        'order': order,
        'back_url': back_url,
        'back_label': back_label,
        'autoprint': request.GET.get('autoprint') == '1',
    })


# =============================================================================
# 3. Authentication (Per-Tab Multi-Account Sessions)
# =============================================================================
def login_view(request):
    """Always render the Sign In form so opening /login/ never auto-hijacks another tab's account."""
    error = None
    username = ''
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        user = authenticate(request, username=username, password=request.POST.get('password', ''))
        if user is not None:
            UserProfile.objects.get_or_create(
                user=user, defaults={'role': UserProfile.Role.ADMIN if user.is_superuser else UserProfile.Role.EMPLOYEE})

            tab_users = dict(request.session.get(TAB_SESSION_KEY) or {})
            if not tab_users:
                # Cycle session key only when starting the first authenticated tab
                request.session.cycle_key()
            tab_id = secrets.token_hex(6)
            tab_users[tab_id] = user.pk
            request.session[TAB_SESSION_KEY] = tab_users
            request.session.modified = True
            request.tab_id = tab_id
            request.user = user

            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            return redirect(append_tab_param(safe_next(request, reverse('dashboard')), tab_id))
        error = 'Invalid username or password. Please try again.'
    return render(request, 'core/auth/login.html', {'error': error, 'username': username,
                                                    'next': request.GET.get('next', '')})


@require_POST
def logout_view(request):
    tab_id = getattr(request, 'tab_id', '')
    tab_users = dict(request.session.get(TAB_SESSION_KEY) or {})
    if tab_id and tab_id in tab_users:
        tab_users.pop(tab_id, None)
        request.tab_id = ''
        if tab_users:
            request.session[TAB_SESSION_KEY] = tab_users
            request.session.modified = True
        else:
            logout(request)
    else:
        logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('login')


# =============================================================================
# 4. Staff portal
# =============================================================================
@login_required
def dashboard(request):
    today = timezone.localdate()
    open_orders = Order.objects.filter(status__in=[Order.Status.PENDING, Order.Status.CONFIRMED])
    low_stock = Product.objects.filter(stock_quantity__lte=F('low_stock_threshold')).select_related('category')
    ctx = {
        'today': today,
        'pending_total': open_orders.filter(status=Order.Status.PENDING).count(),
        'confirmed_total': open_orders.filter(status=Order.Status.CONFIRMED).count(),
        'low_stock': low_stock.order_by('stock_quantity')[:6],
        'low_stock_count': low_stock.count(),
        'open_orders': open_orders.prefetch_related('items').order_by('created_at')[:5],
    }

    if is_admin(request.user):
        today_sales = completed_orders().filter(completed_at__date=today)
        agg = today_sales.aggregate(total=Sum('total_amount'), count=Count('id'))
        period_orders, _ = current_sales_period()
        week = daily_series(completed_orders().filter(completed_at__date__gte=today - timedelta(days=6)),
                            today - timedelta(days=6), today)
        top_today = (OrderItem.objects.filter(order__in=today_sales).values('product_name')
                     .annotate(qty=Sum('quantity')).order_by('-qty')[:5])
        ctx.update({
            'today_revenue': agg['total'] or ZERO,
            'today_count': agg['count'],
            'period_revenue': period_orders.aggregate(t=Sum('total_amount'))['t'] or ZERO,
            'week': week,
            'week_total': sum((d['total'] for d in week), ZERO),
            'recent_orders': Order.objects.prefetch_related('items')[:6],
            'today_shifts': StaffSchedule.objects.filter(date=today).select_related('staff'),
            'top_today': top_today,
        })
        return render(request, 'core/portal/admin_dashboard.html', ctx)

    mine_today = completed_orders().filter(handled_by=request.user, completed_at__date=today)
    ctx.update({
        'my_shifts': request.user.shifts.filter(date__gte=today).order_by('date', 'shift')[:8],
        'shift_today': request.user.shifts.filter(date=today).first(),
        'my_sales_count': mine_today.count(),
        'my_sales_total': mine_today.aggregate(t=Sum('total_amount'))['t'] or ZERO,
    })
    return render(request, 'core/portal/employee_dashboard.html', ctx)


# --- Order queue -------------------------------------------------------------
@login_required
def orders_board(request):
    today = timezone.localdate()
    items = Prefetch('items', queryset=OrderItem.objects.select_related('product'))
    pending = Order.objects.filter(status=Order.Status.PENDING).prefetch_related(items).order_by('created_at')
    confirmed = Order.objects.filter(status=Order.Status.CONFIRMED).prefetch_related(items).order_by('confirmed_at')
    closed = (Order.objects.filter(status__in=[Order.Status.COMPLETED, Order.Status.CANCELLED], updated_at__date=today)
              .select_related('handled_by').order_by('-updated_at')[:12])
    latest = Order.objects.aggregate(m=Max('id'))['m'] or 0
    paid_order = None
    if request.GET.get('paid'):
        paid_order = Order.objects.prefetch_related('items').filter(code=request.GET['paid'].upper()).first()
    return render(request, 'core/portal/orders.html', {
        'pending': pending, 'confirmed': confirmed, 'closed': closed,
        'latest_id': latest, 'payment_methods': Order.PaymentMethod.choices,
        'ewallet_providers': Order.EWalletProvider.choices,
        'paid_order': paid_order,
    })


@login_required
@require_GET
def orders_feed(request):
    return JsonResponse({
        'pending': Order.objects.filter(status=Order.Status.PENDING).count(),
        'confirmed': Order.objects.filter(status=Order.Status.CONFIRMED).count(),
        'latest_id': Order.objects.aggregate(m=Max('id'))['m'] or 0,
    })


def _run_order_action(request, action, success_message):
    try:
        order = action()
    except (services.OrderError, services.StockError) as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, success_message(order))
    return redirect(safe_next(request, reverse('orders')))


@login_required
@require_POST
def order_confirm(request, pk):
    order = get_object_or_404(Order, pk=pk)
    return _run_order_action(
        request, lambda: services.confirm_order(order, request.user),
        lambda o: f'Order {o.number} confirmed – customer can now proceed to the counter.')


@login_required
@require_POST
def order_complete(request, pk):
    order = get_object_or_404(Order, pk=pk)
    form = PaymentForm(request.POST)
    if not form.is_valid():
        first_err = next((errs[0] for errs in form.errors.values() if errs), 'Please enter valid payment details.')
        messages.error(request, first_err)
        return redirect('orders')
    method = form.cleaned_data['payment_method']
    tendered = form.cleaned_data['amount_tendered']
    provider = form.cleaned_data['ewallet_provider']
    reference = form.cleaned_data['payment_reference']

    try:
        completed = services.complete_order(
            order, request.user, method, tendered,
            ewallet_provider=provider, payment_reference=reference,
        )
    except (services.OrderError, services.StockError) as exc:
        messages.error(request, str(exc))
        return redirect('orders')

    text = f'Payment received for order {completed.number}. Inventory and sales updated.'
    if completed.change_due:
        text += f' Change due: ₱{completed.change_due:,.2f}'
    elif completed.payment_reference:
        text += f' ({completed.payment_label} · Ref: {completed.payment_reference})'
    messages.success(request, text)
    return redirect(f"{reverse('orders')}?paid={completed.code}")


@login_required
@require_POST
def order_cancel(request, pk):
    order = get_object_or_404(Order, pk=pk)
    return _run_order_action(
        request, lambda: services.cancel_order(order, request.user),
        lambda o: f'Order {o.number} has been cancelled.')


# --- Counter POS -------------------------------------------------------------
@login_required
def pos(request):
    if request.method == 'POST':
        try:
            raw = json.loads(request.POST.get('items') or '[]')
            wanted = {int(row['id']): int(row['qty']) for row in raw if int(row['qty']) > 0}
        except (ValueError, TypeError, KeyError):
            wanted = {}
        products = Product.objects.in_bulk(list(wanted))
        lines = [(products[pid], qty) for pid, qty in wanted.items() if pid in products]
        try:
            order = services.create_order(
                lines,
                customer_name=request.POST.get('customer_name') or 'Walk-in Customer',
                order_type=request.POST.get('order_type') or Order.OrderType.DINE_IN,
                source=Order.Source.COUNTER, complete=True, user=request.user,
                payment_method=request.POST.get('payment_method') or Order.PaymentMethod.CASH,
                amount_tendered=to_decimal(request.POST.get('amount_tendered')),
                ewallet_provider=request.POST.get('ewallet_provider', ''),
                payment_reference=request.POST.get('payment_reference', ''),
            )
        except (services.StockError, services.OrderError) as exc:
            messages.error(request, str(exc))
            return redirect('pos')
        text = f'Counter sale {order.number} recorded – ₱{order.total_amount:,.2f}.'
        if order.change_due:
            text += f' Change due: ₱{order.change_due:,.2f}'
        elif order.payment_reference:
            text += f' ({order.payment_label} · Ref: {order.payment_reference})'
        messages.success(request, text)
        return redirect(f"{reverse('pos')}?last={order.code}")

    today = timezone.localdate()
    categories = Category.objects.prefetch_related(
        Prefetch('products', queryset=Product.objects.filter(is_available=True).order_by('name')))
    last_order = None
    if request.GET.get('last'):
        last_order = Order.objects.filter(code=request.GET['last'].upper()).first()
    recent = (completed_orders().filter(source=Order.Source.COUNTER, completed_at__date=today)
              .select_related('handled_by').order_by('-completed_at')[:8])
    return render(request, 'core/portal/pos.html', {
        'categories': [c for c in categories if c.products.all()],
        'last_order': last_order, 'recent': recent,
        'payment_methods': Order.PaymentMethod.choices,
        'ewallet_providers': Order.EWalletProvider.choices,
        'order_types': Order.OrderType.choices,
    })


# --- Schedule ----------------------------------------------------------------
@login_required
def schedule(request):
    admin = is_admin(request.user)
    form = ScheduleForm()
    if request.method == 'POST':
        if not admin:
            messages.error(request, 'Only administrators can assign shifts.')
            return redirect('schedule')
        form = ScheduleForm(request.POST)
        if form.is_valid():
            shift = form.save()
            messages.success(request, f'{shift.staff_name} assigned to {shift.shift_name} on {shift.date:%b %d}.')
            return redirect(f"{reverse('schedule')}?week={shift.date:%Y-%m-%d}")

    today = timezone.localdate()
    try:
        anchor = timezone.datetime.strptime(request.GET.get('week', ''), '%Y-%m-%d').date()
    except ValueError:
        anchor = today
    monday = anchor - timedelta(days=anchor.weekday())
    days = [monday + timedelta(days=i) for i in range(7)]
    week_shifts = list(StaffSchedule.objects.filter(date__range=(days[0], days[-1])).select_related('staff'))

    grid = []
    for code, _label in StaffSchedule.Shift.choices:
        name, hours = StaffSchedule.SHIFT_META[code]
        grid.append({
            'code': code, 'name': name, 'hours': hours,
            'cells': [{'date': d, 'is_today': d == today,
                       'items': [s for s in week_shifts if s.date == d and s.shift == code]} for d in days],
        })

    return render(request, 'core/portal/schedule.html', {
        'form': form, 'grid': grid, 'days': days, 'today': today,
        'week_shifts': sorted(week_shifts, key=lambda s: (s.date, s.shift)),
        'prev_week': (monday - timedelta(days=7)).isoformat(),
        'next_week': (monday + timedelta(days=7)).isoformat(),
        'is_current_week': monday <= today <= days[-1],
    })


@admin_required
def schedule_edit(request, pk):
    shift = get_object_or_404(StaffSchedule, pk=pk)
    form = ScheduleForm(request.POST or None, instance=shift)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Shift updated.')
        return redirect(f"{reverse('schedule')}?week={shift.date:%Y-%m-%d}")
    return render(request, 'core/portal/form_page.html', {
        'form': form, 'title': 'Edit Shift', 'subtitle': f'{shift.staff_name} · {shift.date:%A, %b %d %Y}',
        'back_url': reverse('schedule'), 'submit_label': 'Save Shift',
    })


@admin_required
@require_POST
def schedule_delete(request, pk):
    shift = get_object_or_404(StaffSchedule, pk=pk)
    week = shift.date
    shift.delete()
    messages.success(request, 'Shift removed from the roster.')
    return redirect(f"{reverse('schedule')}?week={week:%Y-%m-%d}")


# =============================================================================
# 5. Admin
# =============================================================================
# --- Sales -------------------------------------------------------------------
@admin_required
def sales(request):
    now = timezone.localtime()
    period_orders, last_reset = current_sales_period()
    annual = completed_orders().filter(completed_at__year=now.year).aggregate(t=Sum('total_amount'))['t'] or ZERO
    period = period_orders.aggregate(total=Sum('total_amount'), count=Count('id'))
    today_total = completed_orders().filter(completed_at__date=now.date()).aggregate(t=Sum('total_amount'))['t'] or ZERO
    by_method = (period_orders.values('payment_method').annotate(total=Sum('total_amount'), count=Count('id'))
                 .order_by('-total'))
    method_labels = dict(Order.PaymentMethod.choices)
    period_total = period['total'] or ZERO

    transactions = period_orders.select_related('handled_by').prefetch_related('items').order_by('-completed_at')
    q = request.GET.get('q', '').strip()
    source = request.GET.get('source', '')
    if q:
        transactions = transactions.filter(
            Q(customer_name__icontains=q) | Q(code__icontains=q)
            | Q(payment_reference__icontains=q) | Q(ewallet_provider__icontains=q)
            | Q(items__product_name__icontains=q)
        ).distinct()
    if source in Order.Source.values:
        transactions = transactions.filter(source=source)
    page = Paginator(transactions, 20).get_page(request.GET.get('page'))

    return render(request, 'core/portal/sales.html', {
        'annual_revenue': annual,
        'period_revenue': period_total,
        'period_count': period['count'],
        'avg_ticket': (period_total / period['count']) if period['count'] else ZERO,
        'today_total': today_total,
        'last_reset': last_reset,
        'by_method': [{'label': method_labels.get(r['payment_method'], 'Unspecified'), 'total': r['total'],
                       'count': r['count'], 'pct': int(r['total'] / period_total * 100) if period_total else 0}
                      for r in by_method],
        'page': page, 'q': q, 'source': source, 'sources': Order.Source.choices,
    })


@admin_required
@require_POST
def sales_reset(request):
    SalesResetLog.objects.create(reset_by=request.user)
    messages.success(request, 'Monthly sales and transaction view reset. Annual revenue remains intact.')
    return redirect('sales')


@admin_required
def sales_export(request):
    scope = request.GET.get('scope', 'period')
    qs = completed_orders() if scope == 'all' else current_sales_period()[0]
    qs = qs.select_related('handled_by').prefetch_related('items').order_by('completed_at')
    stamp = timezone.localtime().strftime('%Y%m%d-%H%M')
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="kanto-sales-{scope}-{stamp}.csv"'
    response.write('\ufeff')  # BOM so Excel opens ₱ / UTF-8 correctly
    writer = csv.writer(response)
    writer.writerow(['Order #', 'Code', 'Completed', 'Customer', 'Source', 'Type', 'Items',
                     'Payment', 'E-Wallet', 'Reference #', 'Total', 'Tendered', 'Change', 'Handled by'])
    for o in qs:
        writer.writerow([
            o.number, o.code, timezone.localtime(o.completed_at).strftime('%Y-%m-%d %H:%M') if o.completed_at else '',
            o.customer_name, o.get_source_display(), o.get_order_type_display(),
            '; '.join(f'{i.quantity}x {i.product_name}' for i in o.items.all()),
            o.get_payment_method_display(), o.get_ewallet_provider_display(), o.payment_reference,
            f'{o.total_amount:.2f}',
            f'{o.amount_tendered:.2f}' if o.amount_tendered is not None else '',
            f'{o.change_due:.2f}' if o.change_due is not None else '',
            (o.handled_by.get_full_name() or o.handled_by.username) if o.handled_by else '',
        ])
    return response


# --- Inventory ---------------------------------------------------------------
@admin_required
def inventory(request):
    product_form = ProductForm()
    category_form = CategoryForm()
    open_panel = None

    if request.method == 'POST':
        which = request.POST.get('form')
        if which == 'product':
            product_form = ProductForm(request.POST, request.FILES)
            open_panel = 'product'
            if product_form.is_valid():
                with transaction.atomic():
                    product = product_form.save()
                    if product.stock_quantity:
                        StockMovement.objects.create(product=product, change=product.stock_quantity,
                                                     balance=product.stock_quantity, user=request.user,
                                                     reason=StockMovement.Reason.INITIAL)
                messages.success(request, f'{product.name} added to inventory.')
                return redirect('inventory')
        elif which == 'category':
            category_form = CategoryForm(request.POST, request.FILES)
            open_panel = 'category'
            if category_form.is_valid():
                category = category_form.save()
                messages.success(request, f'Category "{category.name}" created.')
                return redirect('inventory')

    products = Product.objects.select_related('category')
    q = request.GET.get('q', '').strip()
    cat = request.GET.get('category', '')
    status = request.GET.get('status', '')
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if cat.isdigit():
        products = products.filter(category_id=int(cat))
    if status == 'low':
        products = products.filter(stock_quantity__gt=0, stock_quantity__lte=F('low_stock_threshold'))
    elif status == 'out':
        products = products.filter(stock_quantity=0)
    elif status == 'hidden':
        products = products.filter(is_available=False)

    all_products = Product.objects.all()
    stock_value = all_products.aggregate(
        v=Sum(ExpressionWrapper(F('price') * F('stock_quantity'), output_field=DecimalField(max_digits=14, decimal_places=2))))['v']

    return render(request, 'core/portal/inventory.html', {
        'products': products,
        'product_form': product_form, 'category_form': category_form, 'open_panel': open_panel,
        'categories': Category.objects.annotate(n=Count('products')),
        'movements': StockMovement.objects.select_related('product', 'user')[:12],
        'q': q, 'cat': cat, 'status': status,
        'stats': {
            'total': all_products.count(),
            'low': all_products.filter(stock_quantity__gt=0, stock_quantity__lte=F('low_stock_threshold')).count(),
            'out': all_products.filter(stock_quantity=0).count(),
            'value': stock_value or ZERO,
        },
    })


@admin_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    old_qty = product.stock_quantity
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            updated = form.save(commit=False)
            new_qty = updated.stock_quantity
            updated.stock_quantity = old_qty  # stock changes go through the audited service
            updated.save()
            services.set_stock(updated, new_qty, request.user)
        messages.success(request, f'{updated.name} updated.')
        return redirect('inventory')
    return render(request, 'core/portal/form_page.html', {
        'form': form, 'title': 'Edit Product', 'subtitle': product.name, 'multipart': True,
        'preview_image': product.image_url, 'back_url': reverse('inventory'), 'submit_label': 'Save Product',
        'history': product.movements.select_related('user')[:8],
    })


@admin_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        name = product.name
        product.delete()
        messages.success(request, f'{name} deleted. Past orders keep their item names.')
        return redirect('inventory')
    return render(request, 'core/portal/confirm_delete.html', {
        'title': 'Delete Product', 'object_name': product.name,
        'detail': f'{product.category.name} · {product.stock_quantity} in stock',
        'warning': 'Past orders will keep the item name, but the product will disappear from the menu and inventory.',
        'back_url': reverse('inventory'),
    })


@admin_required
@require_POST
def stock_adjust(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = StockAdjustForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter a valid quantity (1 or more).')
        return redirect(safe_next(request, reverse('inventory')))
    amount = form.cleaned_data['amount']
    restock = form.cleaned_data['direction'] == 'in'
    try:
        with transaction.atomic():
            updated = services.adjust_stock(
                product, amount if restock else -amount,
                StockMovement.Reason.RESTOCK if restock else StockMovement.Reason.ADJUSTMENT,
                request.user, form.cleaned_data['note'])
    except services.StockError as exc:
        messages.error(request, str(exc))
    else:
        verb = 'Restocked' if restock else 'Removed'
        messages.success(request, f'{verb} {amount} × {product.name}. New stock: {updated.stock_quantity}.')
    return redirect(safe_next(request, reverse('inventory')))


@admin_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    form = CategoryForm(request.POST or None, request.FILES or None, instance=category)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Category "{category.name}" updated.')
        return redirect('inventory')
    return render(request, 'core/portal/form_page.html', {
        'form': form, 'title': 'Edit Category', 'subtitle': category.name, 'multipart': True,
        'back_url': reverse('inventory'), 'submit_label': 'Save Category',
        'preview_image': category.banner_image.url if category.banner_image else None,
    })


@admin_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    try:
        category.delete()
    except ProtectedError:
        messages.error(request, f'"{category.name}" still has products. Move or delete them first.')
    else:
        messages.success(request, f'Category "{category.name}" deleted.')
    return redirect('inventory')


# --- Reports -----------------------------------------------------------------
@admin_required
def reports(request):
    range_form = DateRangeForm(request.GET or None)
    start, end = range_form.get_range(default_days=30)
    orders = completed_orders().filter(completed_at__date__range=(start, end))
    items = OrderItem.objects.filter(order__in=orders)

    agg = orders.aggregate(revenue=Sum('total_amount'), count=Count('id'))
    revenue = agg['revenue'] or ZERO
    count = agg['count']

    by_category = list(items.values('product__category__name')
                       .annotate(revenue=Sum(LINE_TOTAL), qty=Sum('quantity')).order_by('-revenue'))
    for row in by_category:
        row['name'] = row['product__category__name'] or 'Removed items'
        row['pct'] = int(row['revenue'] / revenue * 100) if revenue else 0

    hours = {r['h']: r['n'] for r in orders.annotate(h=ExtractHour('completed_at')).values('h').annotate(n=Count('id'))}
    open_hours = range(6, 23)
    peak_n = max([hours.get(h, 0) for h in open_hours] + [1])
    hourly = [{'hour': h, 'label': f'{(h % 12) or 12}{"a" if h < 12 else "p"}', 'count': hours.get(h, 0),
               'pct': int(hours.get(h, 0) / peak_n * 100)} for h in open_hours]

    source_rows = {r['source']: r for r in orders.values('source').annotate(total=Sum('total_amount'), n=Count('id'))}

    return render(request, 'core/portal/reports.html', {
        'range_form': range_form, 'start': start, 'end': end,
        'revenue': revenue, 'order_count': count,
        'avg_order': revenue / count if count else ZERO,
        'items_sold': items.aggregate(q=Sum('quantity'))['q'] or 0,
        'cancelled': Order.objects.filter(status=Order.Status.CANCELLED, updated_at__date__range=(start, end)).count(),
        'daily': daily_series(orders, start, end),
        'by_category': by_category,
        'top_products': items.values('product_name').annotate(qty=Sum('quantity'), revenue=Sum(LINE_TOTAL))
                             .order_by('-qty', '-revenue')[:10],
        'hourly': hourly,
        'online': source_rows.get(Order.Source.ONLINE, {}),
        'counter': source_rows.get(Order.Source.COUNTER, {}),
        'low_stock': Product.objects.filter(stock_quantity__lte=F('low_stock_threshold')).select_related('category')
                                    .order_by('stock_quantity'),
    })


# --- Users -------------------------------------------------------------------
@admin_required
def users(request):
    form = UserAccountForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        messages.success(request, f'Account for {user.username} ({user.profile.get_role_display()}) created.')
        return redirect('users')
    accounts = User.objects.select_related('profile').order_by('-is_active', 'first_name', 'username')
    q = request.GET.get('q', '').strip()
    if q:
        accounts = accounts.filter(Q(username__icontains=q) | Q(first_name__icontains=q) |
                                   Q(last_name__icontains=q) | Q(email__icontains=q))
    return render(request, 'core/portal/users.html', {
        'form': form, 'accounts': accounts, 'q': q, 'open_panel': request.method == 'POST',
    })


@admin_required
def user_edit(request, pk):
    target = get_object_or_404(User.objects.select_related('profile'), pk=pk)
    form = UserAccountForm(request.POST or None, instance=target)
    if request.method == 'POST' and form.is_valid():
        if target == request.user and (form.cleaned_data['role'] != UserProfile.Role.ADMIN
                                       or not form.cleaned_data.get('is_active', True)):
            form.add_error(None, 'You cannot remove your own admin access or deactivate yourself.')
        else:
            user = form.save()
            messages.success(request, f'Account for {user.username} updated.')
            return redirect('users')
    return render(request, 'core/portal/form_page.html', {
        'form': form, 'title': 'Edit Account', 'subtitle': f'@{target.username}',
        'back_url': reverse('users'), 'submit_label': 'Save Account',
    })


@admin_required
def user_delete(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, 'You cannot delete the account you are signed in with.')
        return redirect('users')
    if request.method == 'POST':
        username = target.username
        target.delete()
        messages.success(request, f'Account {username} deleted.')
        return redirect('users')
    return render(request, 'core/portal/confirm_delete.html', {
        'title': 'Delete Account', 'object_name': target.get_full_name() or target.username,
        'detail': f'@{target.username}',
        'warning': 'Their scheduled shifts will also be removed. Orders they handled are kept. '
                   'Consider deactivating the account instead.',
        'back_url': reverse('users'),
    })
