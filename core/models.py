"""Data model for the Kanto Kopi Web System."""
import secrets

from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


# ---------------------------------------------------------------------------
# People
# ---------------------------------------------------------------------------
class UserProfile(models.Model):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        EMPLOYEE = 'EMPLOYEE', 'Employee'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.EMPLOYEE)
    position = models.CharField(max_length=60, default='Barista', help_text='Job title, e.g. Barista, Cashier, Cook')
    phone = models.CharField(max_length=30, blank=True)

    def __str__(self):
        return f'{self.user.username} – {self.get_role_display()}'

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN


@receiver(post_save, sender=User)
def ensure_user_profile(sender, instance, created, **kwargs):
    if created:
        role = UserProfile.Role.ADMIN if instance.is_superuser else UserProfile.Role.EMPLOYEE
        UserProfile.objects.get_or_create(user=instance, defaults={'role': role})


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True, blank=True)
    headline = models.CharField(max_length=60, blank=True, help_text='Banner headline on the menu, e.g. "NEED COFFEE?"')
    banner_image = models.ImageField(upload_to='categories/', blank=True, null=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'name']
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or 'category'
            slug, n = base, 2
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f'{base}-{n}', n + 1
            self.slug = slug
        if not self.headline:
            self.headline = f'{self.name}?'.upper()
        super().save(*args, **kwargs)


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    stock_quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=10)
    is_bestseller = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True, help_text='Untick to hide this item from the customer menu')
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category__sort_order', 'name']

    def __str__(self):
        return self.name

    @property
    def is_out_of_stock(self):
        return self.stock_quantity == 0

    @property
    def is_low_stock(self):
        return 0 < self.stock_quantity <= self.low_stock_threshold

    @property
    def stock_status(self):
        if self.is_out_of_stock:
            return 'out'
        if self.is_low_stock:
            return 'low'
        return 'ok'

    @property
    def image_url(self):
        if self.image:
            return self.image.url
        return static('core/images/placeholder.svg')


class StockMovement(models.Model):
    """Audit trail for every change to a product's stock level."""

    class Reason(models.TextChoices):
        INITIAL = 'INITIAL', 'Initial stock'
        RESTOCK = 'RESTOCK', 'Restock'
        SALE = 'SALE', 'Sale'
        ADJUSTMENT = 'ADJUSTMENT', 'Manual adjustment'

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='movements')
    change = models.IntegerField()
    balance = models.PositiveIntegerField(help_text='Stock level after this movement')
    reason = models.CharField(max_length=20, choices=Reason.choices)
    note = models.CharField(max_length=200, blank=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        sign = '+' if self.change >= 0 else ''
        return f'{self.product.name} {sign}{self.change} ({self.get_reason_display()})'


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
def generate_order_code():
    while True:
        code = 'KK-' + secrets.token_hex(3).upper()
        if not Order.objects.filter(code=code).exists():
            return code


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        CONFIRMED = 'Confirmed', 'Confirmed'
        COMPLETED = 'Completed', 'Completed'
        CANCELLED = 'Cancelled', 'Cancelled'

    class Source(models.TextChoices):
        ONLINE = 'ONLINE', 'Online menu'
        COUNTER = 'COUNTER', 'Counter / POS'

    class OrderType(models.TextChoices):
        DINE_IN = 'DINE_IN', 'Dine-in'
        TAKE_OUT = 'TAKE_OUT', 'Take-out'

    class PaymentMethod(models.TextChoices):
        CASH = 'CASH', 'Cash'
        EWALLET = 'EWALLET', 'E-Wallet'
        CARD = 'CARD', 'Card'

    class EWalletProvider(models.TextChoices):
        GCASH = 'GCASH', 'GCash'
        MAYA = 'MAYA', 'Maya'
        GOTYME = 'GOTYME', 'GoTyme Bank'
        SEABANK = 'SEABANK', 'SeaBank'
        SHOPEEPAY = 'SHOPEEPAY', 'ShopeePay'
        GRABPAY = 'GRABPAY', 'GrabPay'
        COINS = 'COINS', 'Coins.ph'
        PALAWANPAY = 'PALAWANPAY', 'PalawanPay'

    code = models.CharField(max_length=12, unique=True, editable=False)
    customer_name = models.CharField(max_length=100, default='Walk-in Customer')
    order_type = models.CharField(max_length=10, choices=OrderType.choices, default=OrderType.DINE_IN)
    notes = models.CharField(max_length=255, blank=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.ONLINE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices, blank=True)
    ewallet_provider = models.CharField(max_length=20, choices=EWalletProvider.choices, blank=True)
    payment_reference = models.CharField(max_length=60, blank=True, help_text='E-wallet transaction reference number')
    amount_tendered = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    handled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='handled_orders')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status', 'created_at'])]

    def __str__(self):
        return f'Order {self.number} – {self.customer_name} ({self.status})'

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = generate_order_code()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('order_status', args=[self.code])

    @property
    def number(self):
        return f'#{self.pk:04d}' if self.pk else '#----'

    @property
    def change_due(self):
        if self.amount_tendered is None:
            return None
        return max(self.amount_tendered - self.total_amount, 0)

    @property
    def payment_label(self):
        if self.payment_method == self.PaymentMethod.EWALLET:
            if self.ewallet_provider:
                return f'E-Wallet ({self.get_ewallet_provider_display()})'
            return 'E-Wallet'
        return self.get_payment_method_display() or '—'

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def is_open(self):
        return self.status in (self.Status.PENDING, self.Status.CONFIRMED)

    @property
    def step(self):
        """Progress step for the customer tracker (1 = placed … 3 = completed)."""
        return {self.Status.PENDING: 1, self.Status.CONFIRMED: 2, self.Status.COMPLETED: 3}.get(self.status, 0)

    @property
    def age_minutes(self):
        return int((timezone.now() - self.created_at).total_seconds() // 60)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name='order_items')
    product_name = models.CharField(max_length=200, help_text='Name snapshot at time of order')
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=8, decimal_places=2, help_text='Unit price at time of order')

    def __str__(self):
        return f'{self.quantity}x {self.product_name} ({self.order.number})'

    @property
    def subtotal(self):
        return self.price * self.quantity


# ---------------------------------------------------------------------------
# Staff scheduling
# ---------------------------------------------------------------------------
class StaffSchedule(models.Model):
    class Shift(models.TextChoices):
        OPENING = 'OPENING', 'Opening (6:00 AM - 2:00 PM)'
        MID = 'MID', 'Mid-Shift (10:00 AM - 6:00 PM)'
        CLOSING = 'CLOSING', 'Closing (2:00 PM - 10:00 PM)'

    SHIFT_META = {
        'OPENING': ('Opening', '6:00 AM – 2:00 PM'),
        'MID': ('Mid-Shift', '10:00 AM – 6:00 PM'),
        'CLOSING': ('Closing', '2:00 PM – 10:00 PM'),
    }

    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shifts')
    role = models.CharField(max_length=50, default='Barista')
    date = models.DateField()
    shift = models.CharField(max_length=10, choices=Shift.choices)
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['date', 'shift']
        constraints = [
            models.UniqueConstraint(
                fields=['staff', 'date', 'shift'], name='unique_staff_shift_per_day',
                violation_error_message='This staff member is already assigned to that shift on that date.',
            ),
        ]

    def __str__(self):
        return f'{self.staff_name} – {self.shift_name} ({self.date})'

    @property
    def staff_name(self):
        return self.staff.get_full_name() or self.staff.username

    @property
    def shift_name(self):
        return self.SHIFT_META.get(self.shift, (self.shift, ''))[0]

    @property
    def shift_hours(self):
        return self.SHIFT_META.get(self.shift, ('', ''))[1]


# ---------------------------------------------------------------------------
# Sales period resets
# ---------------------------------------------------------------------------
class SalesResetLog(models.Model):
    reset_at = models.DateTimeField(default=timezone.now)
    reset_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ['-reset_at']

    def __str__(self):
        return f'Reset at {timezone.localtime(self.reset_at):%Y-%m-%d %H:%M} by {self.reset_by}'
