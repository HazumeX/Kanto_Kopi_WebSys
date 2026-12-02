from datetime import timedelta

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone

from .models import Category, Order, Product, StaffSchedule, UserProfile


class StyledFormMixin:
    """Adds the design-system CSS classes to every widget."""

    def _style_fields(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'check')
            elif isinstance(widget, forms.ClearableFileInput):
                widget.attrs.setdefault('class', 'input input-file')
            else:
                widget.attrs.setdefault('class', 'input')


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------
class ProductForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = ['category', 'name', 'description', 'price', 'stock_quantity',
                  'low_stock_threshold', 'is_bestseller', 'is_available', 'image']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Spanish Latte'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Short description shown on the menu'}),
            'price': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': '120.00'}),
            'stock_quantity': forms.NumberInput(attrs={'min': '0'}),
            'low_stock_threshold': forms.NumberInput(attrs={'min': '0'}),
            'image': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }
        labels = {
            'stock_quantity': 'Stock qty',
            'low_stock_threshold': 'Low-stock alert at',
            'is_bestseller': 'Bestseller',
            'is_available': 'Show on menu',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields['category'].empty_label = 'Select category…'

    def clean_price(self):
        price = self.cleaned_data['price']
        if price <= 0:
            raise forms.ValidationError('Price must be greater than zero.')
        return price


class CategoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'headline', 'sort_order', 'banner_image']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Pastries'}),
            'headline': forms.TextInput(attrs={'placeholder': 'e.g. SWEET TOOTH?'}),
            'sort_order': forms.NumberInput(attrs={'min': '0'}),
            'banner_image': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }
        labels = {'sort_order': 'Menu order', 'banner_image': 'Banner image'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()


class StockAdjustForm(forms.Form):
    DIRECTION_CHOICES = (('in', 'Restock (+)'), ('out', 'Remove (−)'))
    direction = forms.ChoiceField(choices=DIRECTION_CHOICES)
    amount = forms.IntegerField(min_value=1, max_value=10000)
    note = forms.CharField(max_length=200, required=False)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class UserAccountForm(StyledFormMixin, forms.Form):
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'placeholder': 'e.g. maria_barista'}))
    first_name = forms.CharField(max_length=150, required=False, widget=forms.TextInput(attrs={'placeholder': 'Maria'}))
    last_name = forms.CharField(max_length=150, required=False, widget=forms.TextInput(attrs={'placeholder': 'Santos'}))
    email = forms.EmailField(required=False, widget=forms.EmailInput(attrs={'placeholder': 'name@kanto.coffee'}))
    role = forms.ChoiceField(choices=UserProfile.Role.choices, label='System role')
    position = forms.CharField(max_length=60, initial='Barista', label='Position')
    password = forms.CharField(
        required=True, widget=forms.PasswordInput(attrs={'placeholder': 'At least 6 characters', 'autocomplete': 'new-password'}),
    )
    is_active = forms.BooleanField(required=False, initial=True, label='Account active')

    def __init__(self, *args, instance=None, **kwargs):
        self.instance = instance
        if instance is not None:
            profile = getattr(instance, 'profile', None)
            kwargs.setdefault('initial', {
                'username': instance.username, 'first_name': instance.first_name,
                'last_name': instance.last_name, 'email': instance.email, 'is_active': instance.is_active,
                'role': profile.role if profile else UserProfile.Role.EMPLOYEE,
                'position': profile.position if profile else 'Barista',
            })
        super().__init__(*args, **kwargs)
        self._style_fields()
        if instance is not None:
            self.fields['password'].required = False
            self.fields['password'].widget.attrs['placeholder'] = 'Leave blank to keep current password'
        else:
            del self.fields['is_active']

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        qs = User.objects.filter(username__iexact=username)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('That username is already taken.')
        return username

    def clean_password(self):
        password = self.cleaned_data.get('password')
        if password:
            validate_password(password, self.instance)
        return password

    def save(self):
        data = self.cleaned_data
        user = self.instance or User()
        user.username = data['username']
        user.first_name = data['first_name']
        user.last_name = data['last_name']
        user.email = data['email']
        if 'is_active' in data:
            user.is_active = data['is_active']
        if data.get('password'):
            user.set_password(data['password'])
        user.save()
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = data['role']
        profile.position = data['position']
        profile.save()
        return user


# ---------------------------------------------------------------------------
# Scheduling
# ---------------------------------------------------------------------------
class StaffChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        full = obj.get_full_name()
        return f'{full} ({obj.username})' if full else obj.username


class ScheduleForm(StyledFormMixin, forms.ModelForm):
    staff = StaffChoiceField(queryset=User.objects.filter(is_active=True).order_by('first_name', 'username'),
                             empty_label='Select staff member…', label='Staff member')

    class Meta:
        model = StaffSchedule
        fields = ['staff', 'role', 'date', 'shift', 'notes']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'notes': forms.TextInput(attrs={'placeholder': 'Optional notes'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
        if not self.is_bound and not self.instance.pk:
            self.initial.setdefault('date', timezone.localdate())


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
class CheckoutForm(StyledFormMixin, forms.Form):
    customer_name = forms.CharField(max_length=100, label='Your name / Table #',
                                    widget=forms.TextInput(attrs={'placeholder': 'e.g. Juan Dela Cruz / Table 3'}))
    order_type = forms.ChoiceField(choices=Order.OrderType.choices, initial=Order.OrderType.DINE_IN,
                                   widget=forms.RadioSelect)
    notes = forms.CharField(max_length=255, required=False, label='Notes for the barista',
                            widget=forms.TextInput(attrs={'placeholder': 'e.g. Less ice, no onions'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields['order_type'].widget.attrs['class'] = 'segmented-input'


class PaymentForm(forms.Form):
    payment_method = forms.ChoiceField(choices=Order.PaymentMethod.choices, initial=Order.PaymentMethod.CASH)
    amount_tendered = forms.DecimalField(max_digits=10, decimal_places=2, min_value=0, required=False)
    ewallet_provider = forms.ChoiceField(choices=[('', 'Select e-wallet…'), *Order.EWalletProvider.choices], required=False)
    payment_reference = forms.CharField(max_length=60, required=False)

    def clean(self):
        cleaned = super().clean()
        method = cleaned.get('payment_method')
        if method == Order.PaymentMethod.EWALLET:
            if not cleaned.get('ewallet_provider'):
                self.add_error('ewallet_provider', 'Please select an e-wallet provider.')
            ref = (cleaned.get('payment_reference') or '').strip()
            if not ref:
                self.add_error('payment_reference', 'Please enter the e-wallet reference number.')
            cleaned['payment_reference'] = ref
            cleaned['amount_tendered'] = None
        else:
            cleaned['ewallet_provider'] = ''
            cleaned['payment_reference'] = ''
        return cleaned


class DateRangeForm(forms.Form):
    start = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date', 'class': 'input'}))
    end = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date', 'class': 'input'}))

    def get_range(self, default_days=30):
        today = timezone.localdate()
        start = end = None
        if self.is_valid():
            start, end = self.cleaned_data.get('start'), self.cleaned_data.get('end')
        end = end or today
        start = start or (end - timedelta(days=default_days - 1))
        if start > end:
            start, end = end, start
        return start, end
