from django.contrib import admin
from .models import (
    Role, Size, PickupPoint, ProductStock, Product,
    Order, OrderItem, Category, Supplier, Manufacturer,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'point', 'order_date', 'status')
    list_filter = ('status',)
    inlines = [OrderItemInline]


@admin.register(ProductStock)
class ProductStockAdmin(admin.ModelAdmin):
    list_display = ('product', 'size', 'quantity')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'article', 'price', 'discount')
    search_fields = ('name', 'article')


admin.site.register(Role)
admin.site.register(Size)
admin.site.register(PickupPoint)
admin.site.register(OrderItem)
admin.site.register(Category)
admin.site.register(Supplier)
admin.site.register(Manufacturer)
