from django import template
from decimal import Decimal

register = template.Library()


@register.filter
def stock_total(product):
    """Суммирует остатки по всем размерам"""
    return sum(s.quantity for s in product.stock_entries.all())


@register.filter
def discounted_price(product):
    """Возвращает цену со скидкой или None"""
    if product.discount and product.discount > 0:
        return round(product.price * (Decimal('1') - product.discount / Decimal('100')), 2)
    return None


@register.filter
def effective_price(product):
    """Цена с учётом скидки, но никогда не None — для денежных расчётов"""
    if product.discount and product.discount > 0:
        return round(product.price * (Decimal('1') - product.discount / Decimal('100')), 2)
    return product.price


@register.filter
def row_class(product):
    """CSS-класс строки в зависимости от скидки и остатков"""
    total = sum(s.quantity for s in product.stock_entries.all())
    if total == 0:
        return 'row-out-of-stock'
    if product.discount and product.discount > 15:
        return 'row-big-discount'
    return ''
