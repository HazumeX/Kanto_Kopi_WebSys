from django.urls import path

from . import views

urlpatterns = [
    # --- Customer-facing ---------------------------------------------------
    path('', views.menu, name='menu'),
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:product_id>/', views.cart_add, name='cart_add'),
    path('cart/update/<int:product_id>/', views.cart_update, name='cart_update'),
    path('cart/remove/<int:product_id>/', views.cart_remove, name='cart_remove'),
    path('cart/checkout/', views.checkout, name='checkout'),
    path('order/<str:code>/', views.order_status, name='order_status'),
    path('order/<str:code>/status.json', views.order_status_json, name='order_status_json'),

    # --- Authentication ----------------------------------------------------
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # --- Staff portal (all signed-in staff) --------------------------------
    path('portal/', views.dashboard, name='dashboard'),
    path('portal/orders/', views.orders_board, name='orders'),
    path('portal/orders/feed/', views.orders_feed, name='orders_feed'),
    path('portal/orders/<int:pk>/confirm/', views.order_confirm, name='order_confirm'),
    path('portal/orders/<int:pk>/complete/', views.order_complete, name='order_complete'),
    path('portal/orders/<int:pk>/cancel/', views.order_cancel, name='order_cancel'),
    path('portal/orders/<str:code>/receipt/', views.receipt, name='receipt'),
    path('portal/pos/', views.pos, name='pos'),
    path('portal/schedule/', views.schedule, name='schedule'),
    path('portal/schedule/<int:pk>/edit/', views.schedule_edit, name='schedule_edit'),
    path('portal/schedule/<int:pk>/delete/', views.schedule_delete, name='schedule_delete'),

    # --- Admin only --------------------------------------------------------
    path('portal/sales/', views.sales, name='sales'),
    path('portal/sales/reset/', views.sales_reset, name='sales_reset'),
    path('portal/sales/export.csv', views.sales_export, name='sales_export'),
    path('portal/inventory/', views.inventory, name='inventory'),
    path('portal/inventory/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('portal/inventory/<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('portal/inventory/<int:pk>/stock/', views.stock_adjust, name='stock_adjust'),
    path('portal/inventory/categories/<int:pk>/edit/', views.category_edit, name='category_edit'),
    path('portal/inventory/categories/<int:pk>/delete/', views.category_delete, name='category_delete'),
    path('portal/reports/', views.reports, name='reports'),
    path('portal/users/', views.users, name='users'),
    path('portal/users/<int:pk>/edit/', views.user_edit, name='user_edit'),
    path('portal/users/<int:pk>/delete/', views.user_delete, name='user_delete'),
]
