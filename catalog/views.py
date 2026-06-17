import secrets
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from .models import Product, Order, Category, Supplier, Size, ProductStock, OrderItem, PickupPoint
from .forms import ProductForm, OrderForm, CheckoutForm
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce


ROLE_ADMIN = 'Администратор'
ROLE_MANAGER = 'Менеджер'
ROLE_CLIENT = 'Авторизованный клиент'


def _effective_price(product):
    """Цена с учётом скидки (Decimal, никогда не None) — для денежных расчётов."""
    if product.discount and product.discount > 0:
        return round(product.price * (Decimal('1') - product.discount / Decimal('100')), 2)
    return product.price

def get_user_role(user):
    if not user or not user.is_authenticated: return 'Гость'
    return user.role.role_name

def login_view(request):
    if request.method == 'POST':
        if request.POST.get('action') == 'guest':
            request.session['is_guest'] = True
            return redirect('product_list')
        user = authenticate(request, username=request.POST.get('login'), password=request.POST.get('password'))
        if user:
            login(request, user)
            request.session['is_guest'] = False
            return redirect('product_list')
        messages.error(request, 'Неверный логин или пароль')
    return render(request, 'catalog/login.html', {'title': 'Авторизация'})

def logout_view(request):
    logout(request)
    request.session.flush()
    return redirect('login')

def product_list_view(request):
    """
    Список товаров — доступен всем (гость, клиент, менеджер, администратор)[cite: 124].
    Фильтрация, сложный поиск и сортировка в реальном времени по AJAX[cite: 125].
    """
    role = get_user_role(request.user)
    is_guest = not request.user.is_authenticated

    # Подсчитываем общее количество на складе (sum по product_stock) прямо в SQL через annotate.
    # Coalesce превращает значения NULL (если товара нет на складе) в цифру 0, чтобы сортировка не ломалась.
    products_qs = Product.objects.select_related(
        'supplier', 'manufacturer', 'category'
    ).prefetch_related('stock_entries').annotate(
        total_stock=Coalesce(Sum('stock_entries__quantity'), 0)
    )

    # Получаем переданные параметры фильтрации
    search_query = request.GET.get('search', '').strip()
    filter_category = request.GET.get('category', '').strip()
    filter_supplier = request.GET.get('supplier', '').strip()
    sort_by = request.GET.get('sort', 'name')

    # Ограничение прав: фильтрация и поиск отрабатывают только для Менеджера и Администратора [cite: 142]
    if role in (ROLE_MANAGER, ROLE_ADMIN):
        if search_query:
            # Продвинутый поиск: ищет одновременно по всем текстовым полям, включая связанные таблицы
            products_qs = products_qs.filter(
                Q(name__icontains=search_query) |
                Q(article__icontains=search_query) |
                Q(description__icontains=search_query) |
                Q(category__category_name__icontains=search_query) |
                Q(manufacturer__manufacturer_name__icontains=search_query) |
                Q(supplier__supplier_name__icontains=search_query)
            )
        
        if filter_category:
            products_qs = products_qs.filter(category_id=filter_category)
            
        if filter_supplier:
            products_qs = products_qs.filter(supplier_id=filter_supplier)

        # Расширенная карта сортировок, включая сортировку по остаткам total_stock
        sort_options = {
            'name': 'name',
            'price_asc': 'price',
            'price_desc': '-price',
            'discount': '-discount',
            'quantity_asc': 'total_stock',   # По возрастанию остатков
            'quantity_desc': '-total_stock', # По убыванию остатков
        }
        products_qs = products_qs.order_by(sort_options.get(sort_by, 'name'))
    else:
        # Для гостей и обычных клиентов принудительно сортируем по алфавиту
        products_qs = products_qs.order_by('name')

    # Настройка пагинатора на 10 элементов [cite: 165-167]
    paginator = Paginator(products_qs, 10)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'title': 'Список товаров — Магазин обуви',
        'page_obj': page_obj,
        'role': role,
        'is_guest': is_guest,
        'search_query': search_query,
        'filter_category': filter_category,
        'filter_supplier': filter_supplier,
        'sort_by': sort_by,
        'categories': Category.objects.all(),
        'suppliers': Supplier.objects.all(),
    }

    # ГЛАВНАЯ СВЯЗКА AJAX: Если в GET запросе присутствует маркер ajax=1,
    # отдаем только чистый подшаблон карточек без шапки и подвала.
    if request.GET.get('ajax') == '1':
        return render(request, 'catalog/_product_list_partial.html', context)

    # Для обычного захода из браузера отдаем полную страницу
    return render(request, 'catalog/product_list.html', context)


@login_required
def product_add_view(request):
    if get_user_role(request.user) != 'Администратор': 
        return redirect('product_list')
        
    form = ProductForm(request.POST or None, request.FILES or None)
    
    # СУБД (PostgreSQL) генерирует ID сама, но нам нужно его вычислить для интерфейса
    last_product = Product.objects.order_by('-id').first()
    next_id = (last_product.id + 1) if last_product else 1

    if request.method == 'POST' and form.is_valid():
        product = form.save()
        # Сохраняем количество на складе (привязываем к первой доступной размерной сетке)
        size = Size.objects.first()
        if size:
            ProductStock.objects.create(product=product, size=size, quantity=form.cleaned_data['quantity'])
            
        messages.success(request, 'Успех! Товар добавлен в базу данных.')
        return redirect('product_list')

    return render(request, 'catalog/product_form.html', {
        'form': form, 
        'title': 'Добавить товар', 
        'is_edit': False,
        'next_id': next_id
    })

@login_required
def product_edit_view(request, product_id):
    if get_user_role(request.user) != 'Администратор': 
        return redirect('product_list')
        
    product = get_object_or_404(Product, pk=product_id)
    
    # Получаем текущее количество на складе для подстановки в форму
    total_stock = sum(s.quantity for s in product.stock_entries.all())
    
    form = ProductForm(request.POST or None, request.FILES or None, instance=product, initial={'quantity': total_stock})
    
    if request.method == 'POST' and form.is_valid():
        product = form.save()
        
        # Обновляем количество на складе
        stock_entry = product.stock_entries.first()
        if stock_entry:
            stock_entry.quantity = form.cleaned_data['quantity']
            stock_entry.save()
        else:
            size = Size.objects.first()
            if size:
                ProductStock.objects.create(product=product, size=size, quantity=form.cleaned_data['quantity'])

        messages.success(request, 'Успех! Данные товара обновлены.')
        return redirect('product_list')

    return render(request, 'catalog/product_form.html', {
        'form': form, 
        'title': 'Редактировать товар',
        'is_edit': True,
        'product': product
    })


@login_required
def product_delete_view(request, product_id):
    if get_user_role(request.user) != 'Администратор': 
        return redirect('product_list')
        
    product = get_object_or_404(Product, pk=product_id)
    
    # ПРОВЕРКА: Присутствует ли товар хотя бы в одном заказе?
    is_in_orders = OrderItem.objects.filter(product=product).exists()
    
    if request.method == 'POST':
        # Защита на бэкенде: даже если POST-запрос отправлен в обход кнопки
        if is_in_orders:
            messages.error(request, 'Этот товар уже привязан к оформленным заказам клиентов. Вы не можете удалить его. Для снятия с продажи перейдите в режим редактирования и установите количество на складе равным 0.')
            return redirect('product_list')
            
        # Если в заказах нет — безопасно удаляем (метод delete() в модели сам сотрет картинку)
        product.delete()
        messages.success(request, 'Товар был успешно и безвозвратно удален из базы данных.')
        return redirect('product_list')
        
    return render(request, 'catalog/product_confirm_delete.html', {
        'product': product, 
        'title': 'Удаление товара',
        'is_in_orders': is_in_orders # Передаем флаг в шаблон для смены интерфейса
    })


@login_required
def order_list_view(request):
    role = get_user_role(request.user)
    if role in (ROLE_MANAGER, ROLE_ADMIN):
        orders = Order.objects.select_related('user', 'point').order_by('-id')
    elif role == ROLE_CLIENT:
        orders = Order.objects.filter(user=request.user).select_related('point').order_by('-id')
    else:
        return redirect('product_list')

    return render(request, 'catalog/order_list.html', {
        'title': 'Заказы',
        'orders': orders,
        'role': role,
        'is_staff_view': role in (ROLE_MANAGER, ROLE_ADMIN),
    })


# ============================ КОРЗИНА (клиент) ============================

@login_required
def cart_add_view(request, product_id):
    """Добавление товара выбранного размера в сессионную корзину."""
    if get_user_role(request.user) != ROLE_CLIENT:
        return redirect('product_list')

    product = get_object_or_404(Product, pk=product_id)

    if request.method != 'POST':
        return redirect('product_list')

    size_id = request.POST.get('size_id')
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 0

    if quantity < 1:
        messages.error(request, 'Укажите корректное количество.')
        return redirect('product_list')

    # Размер должен реально присутствовать на складе этого товара
    stock = ProductStock.objects.filter(product=product, size_id=size_id).first()
    if not stock or stock.quantity < 1:
        messages.error(request, 'Выбранный размер отсутствует на складе.')
        return redirect('product_list')

    cart = request.session.get('cart', {})
    key = f'{product.id}:{stock.size_id}'
    new_qty = cart.get(key, 0) + quantity
    if new_qty > stock.quantity:
        new_qty = stock.quantity
        messages.warning(request, f'В наличии только {stock.quantity} шт. — добавлено максимально возможное количество.')
    cart[key] = new_qty
    request.session['cart'] = cart
    request.session.modified = True

    messages.success(request, f'Товар «{product.name}» добавлен в корзину.')
    return redirect('product_list')


def _build_cart(request):
    """Собирает позиции корзины с подсчётом сумм. Возвращает (items, grand_total)."""
    cart = request.session.get('cart', {})
    items = []
    grand_total = Decimal('0')
    changed = False

    for key, qty in list(cart.items()):
        try:
            pid, sid = map(int, key.split(':'))
        except ValueError:
            del cart[key]
            changed = True
            continue

        product = Product.objects.filter(pk=pid).select_related('category').first()
        size = Size.objects.filter(pk=sid).first()
        if not product or not size:
            # Товар или размер удалён — выбрасываем позицию из корзины
            del cart[key]
            changed = True
            continue

        unit_price = _effective_price(product)
        line_total = unit_price * qty
        grand_total += line_total
        items.append({
            'key': key,
            'product': product,
            'size': size,
            'quantity': qty,
            'unit_price': unit_price,
            'line_total': line_total,
        })

    if changed:
        request.session['cart'] = cart
        request.session.modified = True

    return items, grand_total


@login_required
def cart_view(request):
    if get_user_role(request.user) != ROLE_CLIENT:
        return redirect('product_list')
    items, grand_total = _build_cart(request)
    return render(request, 'catalog/cart.html', {
        'title': 'Корзина',
        'items': items,
        'grand_total': grand_total,
    })


@login_required
def cart_update_view(request):
    """Изменение количества или удаление позиции корзины."""
    if get_user_role(request.user) != ROLE_CLIENT:
        return redirect('product_list')
    if request.method != 'POST':
        return redirect('cart_view')

    cart = request.session.get('cart', {})
    key = request.POST.get('key')

    if key in cart:
        if request.POST.get('action') == 'remove':
            del cart[key]
        else:
            try:
                quantity = int(request.POST.get('quantity', 1))
            except (TypeError, ValueError):
                quantity = 1
            if quantity < 1:
                del cart[key]
            else:
                # Не даём превысить остаток на складе
                try:
                    pid, sid = map(int, key.split(':'))
                    stock = ProductStock.objects.filter(product_id=pid, size_id=sid).first()
                    if stock and quantity > stock.quantity:
                        quantity = stock.quantity
                        messages.warning(request, f'В наличии только {stock.quantity} шт.')
                except ValueError:
                    pass
                cart[key] = quantity

        request.session['cart'] = cart
        request.session.modified = True

    return redirect('cart_view')


# ============================ ОФОРМЛЕНИЕ ============================

@login_required
def checkout_view(request):
    if get_user_role(request.user) != ROLE_CLIENT:
        return redirect('product_list')

    items, grand_total = _build_cart(request)
    if not items:
        messages.error(request, 'Корзина пуста.')
        return redirect('cart_view')

    form = CheckoutForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        point = form.cleaned_data['point']
        try:
            order = _create_order_from_cart(request, point)
        except _StockError as e:
            messages.error(request, str(e))
            return redirect('cart_view')

        messages.success(request, f'Заказ №{order.id} успешно оформлен. Код получения: {order.pickup_code}.')
        return redirect('order_detail', order_id=order.id)

    return render(request, 'catalog/checkout.html', {
        'title': 'Оформление заказа',
        'items': items,
        'grand_total': grand_total,
        'form': form,
    })


class _StockError(Exception):
    """Нехватка остатков при оформлении — приводит к откату транзакции."""


@transaction.atomic
def _create_order_from_cart(request, point):
    cart = request.session.get('cart', {})
    if not cart:
        raise _StockError('Корзина пуста.')

    locked = {}
    insufficient = []

    # Блокируем строки склада до любой записи, в отсортированном порядке (без deadlock)
    for key in sorted(cart.keys()):
        pid, sid = map(int, key.split(':'))
        qty = int(cart[key])
        stock = ProductStock.objects.select_for_update().filter(product_id=pid, size_id=sid).first()
        if not stock:
            product = Product.objects.filter(pk=pid).first()
            insufficient.append(f'{product.name if product else "Товар"}: нет на складе')
            continue
        if stock.quantity < qty:
            product = Product.objects.filter(pk=pid).first()
            insufficient.append(f'{product.name if product else "Товар"}: запрошено {qty}, в наличии {stock.quantity}')
        locked[key] = stock

    if insufficient:
        # Записей ещё нет — транзакция откатится чисто
        raise _StockError('Недостаточно товара на складе: ' + '; '.join(insufficient))

    order = Order.objects.create(
        user=request.user,
        point=point,
        order_date=timezone.localdate(),
        pickup_code=secrets.token_hex(3).upper()[:10],
        status='Новый',
    )

    for key, stock in locked.items():
        pid, sid = map(int, key.split(':'))
        qty = int(cart[key])
        OrderItem.objects.create(order=order, product_id=pid, size_id=sid, quantity=qty)
        stock.quantity -= qty
        stock.save(update_fields=['quantity'])

    request.session['cart'] = {}
    request.session.modified = True
    return order


# ============================ ЗАКАЗЫ: детали и управление ============================

def _order_items_with_totals(order):
    """Позиции заказа с построчными суммами и общий итог (по текущей цене)."""
    items = []
    grand_total = Decimal('0')
    for item in order.items.select_related('product', 'size').all():
        unit_price = _effective_price(item.product)
        line_total = unit_price * item.quantity
        grand_total += line_total
        items.append({
            'item': item,
            'unit_price': unit_price,
            'line_total': line_total,
        })
    return items, grand_total


@login_required
def order_detail_view(request, order_id):
    role = get_user_role(request.user)
    if role in (ROLE_MANAGER, ROLE_ADMIN):
        order = get_object_or_404(Order.objects.select_related('user', 'point'), pk=order_id)
    elif role == ROLE_CLIENT:
        order = get_object_or_404(Order.objects.select_related('point'), pk=order_id, user=request.user)
    else:
        return redirect('product_list')

    items, grand_total = _order_items_with_totals(order)

    return render(request, 'catalog/order_detail.html', {
        'title': f'Заказ №{order.id}',
        'order': order,
        'items': items,
        'grand_total': grand_total,
        'role': role,
        'can_change_status': role in (ROLE_MANAGER, ROLE_ADMIN),
        'can_edit': role == ROLE_ADMIN,
        'can_delete': role == ROLE_ADMIN,
        'can_cancel': role == ROLE_CLIENT and order.user_id == request.user.id and order.status == 'Новый',
        'status_choices': Order.STATUS_CHOICES,
    })


@login_required
def order_status_view(request, order_id):
    if get_user_role(request.user) not in (ROLE_MANAGER, ROLE_ADMIN):
        return redirect('product_list')

    order = get_object_or_404(Order, pk=order_id)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        valid = [c[0] for c in Order.STATUS_CHOICES]
        if new_status in valid:
            order.status = new_status
            order.save(update_fields=['status'])
            messages.success(request, f'Статус заказа №{order.id} изменён на «{new_status}».')
        else:
            messages.error(request, 'Недопустимый статус.')

    return redirect('order_detail', order_id=order.id)


def _restore_stock(order):
    """Возврат остатков на склад по позициям заказа."""
    for item in order.items.all():
        stock = ProductStock.objects.select_for_update().filter(
            product_id=item.product_id, size_id=item.size_id).first()
        if stock:
            stock.quantity += item.quantity
            stock.save(update_fields=['quantity'])
        else:
            ProductStock.objects.create(
                product_id=item.product_id, size_id=item.size_id, quantity=item.quantity)


@login_required
def order_cancel_view(request, order_id):
    """Отмена клиентом своего заказа в статусе «Новый» с возвратом остатков."""
    if get_user_role(request.user) != ROLE_CLIENT:
        return redirect('product_list')
    if request.method != 'POST':
        return redirect('order_detail', order_id=order_id)

    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(), pk=order_id, user=request.user)
        # Повторная проверка статуса уже под блокировкой (защита от гонки)
        if order.status != 'Новый':
            messages.error(request, 'Этот заказ уже нельзя отменить.')
            return redirect('order_detail', order_id=order.id)

        _restore_stock(order)
        order.status = 'Отменен'
        order.save(update_fields=['status'])

    messages.success(request, f'Заказ №{order.id} отменён, товары возвращены на склад.')
    return redirect('order_detail', order_id=order.id)


@login_required
def order_edit_view(request, order_id):
    """Редактирование шапки заказа администратором."""
    if get_user_role(request.user) != ROLE_ADMIN:
        return redirect('product_list')

    order = get_object_or_404(Order, pk=order_id)
    form = OrderForm(request.POST or None, instance=order)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Заказ №{order.id} обновлён.')
        return redirect('order_detail', order_id=order.id)

    return render(request, 'catalog/order_form.html', {
        'form': form,
        'title': f'Редактировать заказ №{order.id}',
        'order': order,
    })


@login_required
def order_delete_view(request, order_id):
    """Удаление заказа администратором. Для активных заказов остатки возвращаются."""
    if get_user_role(request.user) != ROLE_ADMIN:
        return redirect('product_list')

    order = get_object_or_404(Order, pk=order_id)

    if request.method == 'POST':
        with transaction.atomic():
            if order.status not in ('Завершен', 'Отменен'):
                _restore_stock(order)
            order_num = order.id
            order.delete()  # CASCADE удалит позиции заказа
        messages.success(request, f'Заказ №{order_num} удалён.')
        return redirect('order_list')

    return render(request, 'catalog/order_confirm_delete.html', {
        'title': f'Удаление заказа №{order.id}',
        'order': order,
    })
