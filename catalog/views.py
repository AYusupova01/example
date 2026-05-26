from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.core.paginator import Paginator
from django.contrib import messages
from .models import Product, Order, Category, Supplier
from .forms import ProductForm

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
    Список товаров — доступен всем (гость, клиент, менеджер, администратор).
    Фильтрация, поиск и сортировка — только для менеджера и администратора.
    """
    role = get_user_role(request.user)
    is_guest = not request.user.is_authenticated

    # Базовый queryset: загружаем связанные данные сразу (JOIN в SQL)
    # select_related — для ForeignKey (поставщик, производитель, категория)
    # prefetch_related — для обратных связей (остатки на складе)
    products_qs = Product.objects.select_related(
        'supplier', 'manufacturer', 'category'
    ).prefetch_related('stock_entries')

    # Переменные для шаблона
    search_query = ''
    filter_category = ''
    filter_supplier = ''
    sort_by = 'name'
    print("23")
    # Фильтрация доступна только менеджеру и администратору
    if role in (ROLE_MANAGER, ROLE_ADMIN):
        search_query = request.GET.get('search', '').strip()
        filter_category = request.GET.get('category', '').strip()
        filter_supplier = request.GET.get('supplier', '').strip()
        sort_by = request.GET.get('sort', 'name')

        if search_query:
            # Q() позволяет делать сложные условия (OR)
            products_qs = products_qs.filter(
                Q(name__icontains=search_query) |
                Q(article__icontains=search_query) |
                Q(description__icontains=search_query)
            )

        if filter_category:
            products_qs = products_qs.filter(category_id=filter_category)

        if filter_supplier:
            products_qs = products_qs.filter(supplier_id=filter_supplier)

        sort_options = {
            'name':       'name',
            'price_asc':  'price',
            'price_desc': '-price',
            'discount':   '-discount',
        }
        products_qs = products_qs.order_by(sort_options.get(sort_by, 'name'))

    # Пагинация: 10 товаров на страницу
    paginator = Paginator(products_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page', 1))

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
    print("page_obj", page_obj)
    return render(request, 'catalog/product_list.html', context)

@login_required
def product_add_view(request):
    if get_user_role(request.user) != 'Администратор': return redirect('product_list')
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Товар добавлен')
        return redirect('product_list')
    return render(request, 'catalog/product_form.html', {'form': form, 'title': 'Добавить товар'})

@login_required
def product_edit_view(request, product_id):
    if get_user_role(request.user) != 'Администратор': return redirect('product_list')
    product = get_object_or_404(Product, pk=product_id)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Товар обновлен')
        return redirect('product_list')
    return render(request, 'catalog/product_form.html', {'form': form, 'title': 'Редактировать товар'})

@login_required
def product_delete_view(request, product_id):
    if get_user_role(request.user) != 'Администратор': return redirect('product_list')
    product = get_object_or_404(Product, pk=product_id)
    if request.method == 'POST':
        product.delete()
        messages.success(request, 'Товар удален')
        return redirect('product_list')
    return render(request, 'catalog/product_confirm_delete.html', {'product': product, 'title': 'Удалить товар'})

@login_required
def order_list_view(request):
    if get_user_role(request.user) not in ('Менеджер', 'Администратор'): return redirect('product_list')
    orders = Order.objects.all()
    return render(request, 'catalog/order_list.html', {'orders': orders})
from django.shortcuts import render

# Create your views here.
