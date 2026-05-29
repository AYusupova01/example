import os
from PIL import Image
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.conf import settings


class Role(models.Model):
    role_name = models.CharField(max_length=50, unique=True, verbose_name='Роль')

    class Meta:
        db_table = 'roles'
        verbose_name = 'Роль'
        verbose_name_plural = 'Роли'

    def __str__(self): return self.role_name


class AppUserManager(BaseUserManager):
    def create_user(self, login, password=None, **extra_fields):
        if not login: raise ValueError('Логин обязателен')
        user = self.model(login=login, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, login, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(login, password, **extra_fields)


class AppUser(AbstractBaseUser, PermissionsMixin):
    full_name = models.CharField(max_length=150, verbose_name='ФИО')
    login = models.CharField(max_length=100, unique=True, verbose_name='Логин')
    role = models.ForeignKey(Role, on_delete=models.RESTRICT, related_name='users', verbose_name='Роль')
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = AppUserManager()
    USERNAME_FIELD = 'login'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self): return self.full_name


class Supplier(models.Model):
    supplier_name = models.CharField(max_length=150, unique=True, verbose_name='Поставщик')

    class Meta: db_table = 'suppliers'

    def __str__(self): return self.supplier_name


class Manufacturer(models.Model):
    manufacturer_name = models.CharField(max_length=150, unique=True, verbose_name='Производитель')

    class Meta: db_table = 'manufacturers'

    def __str__(self): return self.manufacturer_name


class Category(models.Model):
    category_name = models.CharField(max_length=100, unique=True, verbose_name='Категория')

    class Meta: db_table = 'categories'

    def __str__(self): return self.category_name


class Product(models.Model):
    article = models.CharField(max_length=20, unique=True, verbose_name='Артикул')
    name = models.CharField(max_length=200, verbose_name='Наименование')
    unit = models.CharField(max_length=20, default='шт.', verbose_name='Единица измерения')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Цена')
    supplier = models.ForeignKey('Supplier', on_delete=models.RESTRICT, verbose_name='Поставщик')
    manufacturer = models.ForeignKey('Manufacturer', on_delete=models.RESTRICT, verbose_name='Производитель')
    category = models.ForeignKey('Category', on_delete=models.RESTRICT, verbose_name='Категория')
    discount = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='Скидка (%)') 
    description = models.TextField(blank=True, null=True, verbose_name='Описание')
    
    # Поле изображения [cite: 40]
    image = models.ImageField(upload_to='products/', blank=True, null=True, verbose_name='Фото')
    
    class Meta: 
        db_table = 'products'
        
    def __str__(self): 
        return f'{self.name} ({self.article})'

    # Переопределение метода сохранения
    def save(self, *args, **kwargs):
        # 1. Удаление старого фото при его замене
        try:
            # Получаем текущий объект из базы данных (до сохранения новых данных)
            this = Product.objects.get(id=self.id)
            # Если фото было, и теперь оно другое (или удалено)
            if this.image and this.image != self.image:
                if os.path.isfile(this.image.path):
                    os.remove(this.image.path) # Физически удаляем файл
        except Product.DoesNotExist:
            pass # Это добавление нового товара, старого фото еще нет

        # Сначала вызываем оригинальный метод save(), чтобы файл сохранился на диск
        super().save(*args, **kwargs)

        # 2. Обрезка сохраненного изображения до нужных размеров
        if self.image and os.path.exists(self.image.path):
            img = Image.open(self.image.path)
            target_size = (300, 200)
            
            # Если размер не совпадает с требуемым — меняем его
            if img.size != target_size:
                # Изменяем размер (используем LANCZOS для сохранения качества)
                img = img.resize(target_size, Image.Resampling.LANCZOS)
                # Перезаписываем файл
                img.save(self.image.path)

    # Переопределение метода удаления
    def delete(self, *args, **kwargs):
        # Сохраняем путь к файлу перед удалением объекта из БД
        if self.image and os.path.isfile(self.image.path):
            os.remove(self.image.path)
            
        # Удаляем саму запись из базы данных
        super().delete(*args, **kwargs)



class Size(models.Model):
    size_value = models.CharField(max_length=10, unique=True, verbose_name='Размер')

    class Meta: db_table = 'sizes'

    def __str__(self): return self.size_value


class ProductStock(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='stock_entries', verbose_name='Товар')
    size = models.ForeignKey(Size, on_delete=models.RESTRICT, verbose_name='Размер')
    quantity = models.IntegerField(default=0, verbose_name='Количество')

    class Meta:
        db_table = 'product_stock'
        unique_together = ('product', 'size')


class PickupPoint(models.Model):
    postal_code = models.CharField(max_length=10, verbose_name='Индекс')
    city = models.CharField(max_length=100, verbose_name='Город')
    street = models.CharField(max_length=200, verbose_name='Улица')
    building = models.CharField(max_length=20, blank=True, null=True)

    class Meta: db_table = 'pickup_points'

    def __str__(self): return f'{self.city}, ул. {self.street}'


class Order(models.Model):
    STATUS_CHOICES = [('Новый', 'Новый'), ('В обработке', 'В обработке'), ('Завершен', 'Завершен'),
                      ('Отменен', 'Отменен')]
    user = models.ForeignKey(AppUser, on_delete=models.RESTRICT, related_name='orders', verbose_name='Клиент')
    point = models.ForeignKey(PickupPoint, on_delete=models.RESTRICT, verbose_name='Пункт выдачи')
    order_date = models.DateField(verbose_name='Дата заказа')
    delivery_date = models.DateField(blank=True, null=True, verbose_name='Дата доставки')
    pickup_code = models.CharField(max_length=10, blank=True, null=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Новый')

    class Meta: db_table = 'orders'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.RESTRICT)
    size = models.ForeignKey(Size, on_delete=models.RESTRICT)
    quantity = models.IntegerField()

    class Meta: db_table = 'order_items'



# Create your models here.
