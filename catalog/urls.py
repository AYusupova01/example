from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('products/', views.product_list_view, name='product_list'),
    path('products/add/', views.product_add_view, name='product_add'),
    path('products/<int:product_id>/edit/', views.product_edit_view, name='product_edit'),
    path('products/<int:product_id>/delete/', views.product_delete_view, name='product_delete'),
    path('orders/', views.order_list_view, name='order_list'),

    path('cart/', views.cart_view, name='cart_view'),
    path('cart/add/<int:product_id>/', views.cart_add_view, name='cart_add'),
    path('cart/update/', views.cart_update_view, name='cart_update'),
    path('checkout/', views.checkout_view, name='checkout'),

    path('orders/<int:order_id>/', views.order_detail_view, name='order_detail'),
    path('orders/<int:order_id>/status/', views.order_status_view, name='order_status'),
    path('orders/<int:order_id>/cancel/', views.order_cancel_view, name='order_cancel'),
    path('orders/<int:order_id>/edit/', views.order_edit_view, name='order_edit'),
    path('orders/<int:order_id>/delete/', views.order_delete_view, name='order_delete'),
]
