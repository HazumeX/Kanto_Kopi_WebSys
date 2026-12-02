from django.contrib import admin

from .models import (Category, Order, OrderItem, Product, SalesResetLog, StaffSchedule,
                     StockMovement, UserProfile)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'position', 'phone')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'headline', 'sort_order')
    list_editable = ('sort_order',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'stock_quantity', 'low_stock_threshold', 'is_bestseller', 'is_available')
    list_filter = ('category', 'is_bestseller', 'is_available')
    list_editable = ('price', 'is_bestseller', 'is_available')
    search_fields = ('name', 'description')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'product_name', 'quantity', 'price')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('number', 'code', 'customer_name', 'source', 'status', 'total_amount',
                    'payment_method', 'ewallet_provider', 'payment_reference', 'created_at')
    list_filter = ('status', 'source', 'order_type', 'payment_method', 'ewallet_provider', 'created_at')
    search_fields = ('code', 'customer_name', 'payment_reference')
    readonly_fields = ('code', 'created_at', 'updated_at', 'confirmed_at', 'completed_at')
    inlines = [OrderItemInline]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'product', 'change', 'balance', 'reason', 'user', 'note')
    list_filter = ('reason', 'product')


@admin.register(StaffSchedule)
class StaffScheduleAdmin(admin.ModelAdmin):
    list_display = ('date', 'staff', 'shift', 'role', 'notes')
    list_filter = ('shift', 'date')


admin.site.register(SalesResetLog)
