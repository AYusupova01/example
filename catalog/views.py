from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.core.paginator import Paginator
from django.contrib import messages
from .models import Product, Order, Category, Supplier, Size, ProductStock, OrderItem
from .forms import ProductForm
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce


ROLE_ADMIN = 'Администратор'
ROLE_MANAGER = 'Менеджер'
ROLE_CLIENT = 'Авторизованный клиент'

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
    if get_user_role(request.user) not in ('Менеджер', 'Администратор'): return redirect('product_list')
    orders = Order.objects.all()
    return render(request, 'catalog/order_list.html', {'orders': orders})
from django.shortcuts import render

# Create your views here.
