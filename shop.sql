-- ============================================================
-- Адаптированный скрипт для моделей Django (магазин обуви)
-- Соответствует классам: Role, AppUser, Supplier, Manufacturer,
-- Category, Product, Size, ProductStock, PickupPoint, Order, OrderItem
-- ============================================================

DROP TABLE IF EXISTS order_items   CASCADE;
DROP TABLE IF EXISTS orders        CASCADE;
DROP TABLE IF EXISTS product_stock CASCADE;
DROP TABLE IF EXISTS products      CASCADE;
DROP TABLE IF EXISTS pickup_points CASCADE;
DROP TABLE IF EXISTS users         CASCADE;
DROP TABLE IF EXISTS roles         CASCADE;
DROP TABLE IF EXISTS suppliers     CASCADE;
DROP TABLE IF EXISTS manufacturers CASCADE;
DROP TABLE IF EXISTS categories    CASCADE;
DROP TABLE IF EXISTS sizes         CASCADE;

-- Роли
CREATE TABLE roles (
    id        SERIAL       PRIMARY KEY,
    role_name VARCHAR(50)  NOT NULL UNIQUE
);

-- Пользователи (AbstractBaseUser + PermissionsMixin)
CREATE TABLE users (
    id           SERIAL       PRIMARY KEY,
    full_name    VARCHAR(150) NOT NULL,
    login        VARCHAR(100) NOT NULL UNIQUE,
    password     VARCHAR(128) NOT NULL,
    role_id      INT          NOT NULL,
    last_login   TIMESTAMPTZ  NULL,
    is_superuser BOOLEAN      NOT NULL DEFAULT FALSE,
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE,
    is_staff     BOOLEAN      NOT NULL DEFAULT FALSE,
    CONSTRAINT fk_users_role
        FOREIGN KEY (role_id) REFERENCES roles (id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- Поставщики
CREATE TABLE suppliers (
    id            SERIAL      PRIMARY KEY,
    supplier_name VARCHAR(150) NOT NULL UNIQUE
);

-- Производители
CREATE TABLE manufacturers (
    id                SERIAL      PRIMARY KEY,
    manufacturer_name VARCHAR(150) NOT NULL UNIQUE
);

-- Категории
CREATE TABLE categories (
    id            SERIAL      PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE
);

-- Товары
CREATE TABLE products (
    id              SERIAL          PRIMARY KEY,
    article         VARCHAR(20)     NOT NULL UNIQUE,
    name            VARCHAR(200)    NOT NULL,
    unit            VARCHAR(20)     NOT NULL DEFAULT 'шт.',
    price           NUMERIC(10,2)   NOT NULL CHECK (price >= 0),
    supplier_id     INT             NOT NULL,
    manufacturer_id INT             NOT NULL,
    category_id     INT             NOT NULL,
    discount        NUMERIC(5,2)    NOT NULL DEFAULT 0 CHECK (discount >= 0 AND discount <= 100),
    description     TEXT,
    image           VARCHAR(500),
    CONSTRAINT fk_products_supplier
        FOREIGN KEY (supplier_id)     REFERENCES suppliers (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_products_manufacturer
        FOREIGN KEY (manufacturer_id) REFERENCES manufacturers (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id)     REFERENCES categories (id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- Размеры
CREATE TABLE sizes (
    id         SERIAL      PRIMARY KEY,
    size_value VARCHAR(10) NOT NULL UNIQUE
);

-- Остатки товаров на складе
CREATE TABLE product_stock (
    id         SERIAL  PRIMARY KEY,
    product_id INT     NOT NULL,
    size_id    INT     NOT NULL,
    quantity   INT     NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    CONSTRAINT fk_stock_product
        FOREIGN KEY (product_id) REFERENCES products (id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_stock_size
        FOREIGN KEY (size_id) REFERENCES sizes (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT uq_stock UNIQUE (product_id, size_id)
);

-- Пункты выдачи
CREATE TABLE pickup_points (
    id          SERIAL      PRIMARY KEY,
    postal_code VARCHAR(10) NOT NULL,
    city        VARCHAR(100) NOT NULL,
    street      VARCHAR(200) NOT NULL,
    building    VARCHAR(20)
);

-- Заказы
CREATE TABLE orders (
    id            SERIAL      PRIMARY KEY,
    user_id       INT         NOT NULL,
    point_id      INT         NOT NULL,
    order_date    DATE        NOT NULL,
    delivery_date DATE,
    pickup_code   VARCHAR(10),
    status        VARCHAR(50) NOT NULL DEFAULT 'Новый',
    CONSTRAINT fk_orders_user
        FOREIGN KEY (user_id)  REFERENCES users (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_orders_point
        FOREIGN KEY (point_id) REFERENCES pickup_points (id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- Состав заказа
CREATE TABLE order_items (
    id         SERIAL PRIMARY KEY,
    order_id   INT    NOT NULL,
    product_id INT    NOT NULL,
    size_id    INT    NOT NULL,
    quantity   INT    NOT NULL CHECK (quantity > 0),
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id)   REFERENCES orders (id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_items_product
        FOREIGN KEY (product_id) REFERENCES products (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_items_size
        FOREIGN KEY (size_id)    REFERENCES sizes (id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- ============================================================
-- Начальные данные
-- ============================================================

INSERT INTO roles (role_name) VALUES
    ('Администратор'),
    ('Менеджер'),
    ('Авторизованный клиент'),
    ('Гость')
ON CONFLICT (role_name) DO NOTHING;

INSERT INTO suppliers (supplier_name) VALUES
    ('Kari'),
    ('Обувь для вас')
ON CONFLICT (supplier_name) DO NOTHING;

INSERT INTO manufacturers (manufacturer_name) VALUES
    ('Kari'),
    ('Marco Tozzi'),
    ('Рос'),
    ('Rieker'),
    ('Alessio Nesca'),
    ('CROSBY')
ON CONFLICT (manufacturer_name) DO NOTHING;

INSERT INTO categories (category_name) VALUES
    ('Женская обувь'),
    ('Мужская обувь')
ON CONFLICT (category_name) DO NOTHING;

INSERT INTO sizes (size_value) VALUES
    ('35'), ('36'), ('37'), ('38'), ('39'),
    ('40'), ('41'), ('42'), ('43'), ('44'), ('45')
ON CONFLICT (size_value) DO NOTHING;

-- Пользователи: пароль пока хранится открытым текстом (нужен хэш для Django)
INSERT INTO users (full_name, login, password, role_id, is_superuser, is_staff, is_active)
VALUES
    ('Никифорова Весения Николаевна',  '94d5ous@gmail.com',    'uzWC67',
        (SELECT id FROM roles WHERE role_name = 'Администратор'), true, true, true),
    ('Сазонов Руслан Германович',      'uth4iz@mail.com',      '2L6KZG',
        (SELECT id FROM roles WHERE role_name = 'Администратор'), true, true, true),
    ('Одинцов Серафим Артёмович',      'yzls62@outlook.com',   'JlFRCZ',
        (SELECT id FROM roles WHERE role_name = 'Администратор'), true, true, true),
    ('Степанов Михаил Артёмович',      '1diph5e@tutanota.com', '8ntwUp',
        (SELECT id FROM roles WHERE role_name = 'Менеджер'), false, true, true),
    ('Ворсин Петр Евгеньевич',         'tjde7c@yahoo.com',     'YOyhfR',
        (SELECT id FROM roles WHERE role_name = 'Менеджер'), false, true, true),
    ('Старикова Елена Павловна',       'wpmrc3do@tutanota.com','RSbvHv',
        (SELECT id FROM roles WHERE role_name = 'Менеджер'), false, true, true),
    ('Михайлюк Анна Вячеславовна',     '5d4zbu@tutanota.com',  'rwVDh9',
        (SELECT id FROM roles WHERE role_name = 'Авторизованный клиент'), false, false, true),
    ('Ситдикова Елена Анатольевна',    'ptec8ym@yahoo.com',    'LdNyos',
        (SELECT id FROM roles WHERE role_name = 'Авторизованный клиент'), false, false, true),
    ('Ворсин Петр Евгеньевич',         '1qz4kw@mail.com',      'gynQMT',
        (SELECT id FROM roles WHERE role_name = 'Авторизованный клиент'), false, false, true),
    ('Старикова Елена Павловна',       '4np6se@mail.com',      'AtnDjr',
        (SELECT id FROM roles WHERE role_name = 'Авторизованный клиент'), false, false, true)
ON CONFLICT (login) DO NOTHING;

INSERT INTO pickup_points (postal_code, city, street, building) VALUES
    ('420151', 'Лесной', 'Вишневая',        '32'),
    ('125061', 'Лесной', 'Подгорная',       '8'),
    ('630370', 'Лесной', 'Шоссейная',       '24'),
    ('400562', 'Лесной', 'Зеленая',         '32'),
    ('614510', 'Лесной', 'Маяковского',     '47'),
    ('410542', 'Лесной', 'Светлая',         '46'),
    ('620839', 'Лесной', 'Цветочная',       '8'),
    ('443890', 'Лесной', 'Коммунистическая','1'),
    ('603379', 'Лесной', 'Спортивная',      '46'),
    ('603721', 'Лесной', 'Гоголя',          '41'),
    ('410172', 'Лесной', 'Северная',        '13'),
    ('614611', 'Лесной', 'Молодежная',      '50'),
    ('454311', 'Лесной', 'Новая',           '19'),
    ('660007', 'Лесной', 'Октябрьская',     '19'),
    ('603036', 'Лесной', 'Садовая',         '4'),
    ('394060', 'Лесной', 'Фрунзе',          '43'),
    ('410661', 'Лесной', 'Школьная',        '50'),
    ('625590', 'Лесной', 'Коммунистическая','20'),
    ('625683', 'Лесной', '8 Марта',         NULL),
    ('450983', 'Лесной', 'Комсомольская',   '26'),
    ('394782', 'Лесной', 'Чехова',          '3'),
    ('603002', 'Лесной', 'Дзержинского',    '28'),
    ('450558', 'Лесной', 'Набережная',      '30'),
    ('344288', 'Лесной', 'Чехова',          '1'),
    ('614164', 'Лесной', 'Степная',         '30'),
    ('394242', 'Лесной', 'Коммунистическая','43'),
    ('660540', 'Лесной', 'Солнечная',       '25'),
    ('125837', 'Лесной', 'Шоссейная',       '40'),
    ('125703', 'Лесной', 'Партизанская',    '49'),
    ('625283', 'Лесной', 'Победы',          '46'),
    ('614753', 'Лесной', 'Полевая',         '35'),
    ('426030', 'Лесной', 'Маяковского',     '44'),
    ('450375', 'Лесной', 'Клубная',         '44'),
    ('625560', 'Лесной', 'Некрасова',       '12'),
    ('630201', 'Лесной', 'Комсомольская',   '17'),
    ('190949', 'Лесной', 'Мичурина',        '26');

INSERT INTO products (article, name, unit, price, supplier_id, manufacturer_id, category_id, discount, description, image) VALUES
    ('A112T4', 'Ботинки',      'шт.', 4990.00, 1, 1, 1,  3, 'Женские Ботинки демисезонные kari',                                      '1.jpg'),
    ('F635R4', 'Ботинки',      'шт.', 3244.00, 2, 2, 1,  2, 'Ботинки Marco Tozzi женские демисезонные, размер 39, цвет бежевый',      '2.jpg'),
    ('H782T5', 'Туфли',        'шт.', 4499.00, 1, 1, 2,  4, 'Туфли kari мужские классика MYZ21AW-450A, размер 43, цвет: черный',      '3.jpg'),
    ('G783F5', 'Ботинки',      'шт.', 5900.00, 1, 3, 2,  2, 'Мужские ботинки Рос-Обувь кожаные с натуральным мехом',                  '4.jpg'),
    ('J384T6', 'Ботинки',      'шт.', 3800.00, 2, 4, 2,  2, 'B3430/14 Полуботинки мужские Rieker',                                    '5.jpg'),
    ('D572U8', 'Кроссовки',    'шт.', 4100.00, 2, 3, 2,  3, '129615-4 Кроссовки мужские',                                             '6.jpg'),
    ('F572H7', 'Туфли',        'шт.', 2700.00, 1, 2, 1,  2, 'Туфли Marco Tozzi женские летние, размер 39, цвет черный',               '7.jpg'),
    ('D329H3', 'Полуботинки',  'шт.', 1890.00, 2, 5, 1,  4, 'Полуботинки Alessio Nesca женские 3-30797-47, размер 37, цвет: бордовый','8.jpg'),
    ('B320R5', 'Туфли',        'шт.', 4300.00, 1, 4, 1,  2, 'Туфли Rieker женские демисезонные, размер 41, цвет коричневый',           '9.jpg'),
    ('G432E4', 'Туфли',        'шт.', 2800.00, 1, 1, 1,  3, 'Туфли kari женские TR-YR-413017, размер 37, цвет: черный',               '10.jpg'),
    ('S213E3', 'Полуботинки',  'шт.', 2156.00, 2, 6, 2,  3, '407700/01-01 Полуботинки мужские CROSBY',                                NULL),
    ('E482R4', 'Полуботинки',  'шт.', 1800.00, 1, 1, 1,  2, 'Полуботинки kari женские MYZ20S-149, размер 41, цвет: черный',           NULL),
    ('S634B5', 'Кеды',         'шт.', 5500.00, 2, 6, 2,  3, 'Кеды Caprice мужские демисезонные, размер 42, цвет черный',              NULL),
    ('K345R4', 'Полуботинки',  'шт.', 2100.00, 2, 6, 2,  2, '407700/01-02 Полуботинки мужские CROSBY',                               NULL),
    ('O754F4', 'Туфли',        'шт.', 5400.00, 2, 4, 1,  4, 'Туфли женские демисезонные Rieker артикул 55073-68/37',                  NULL),
    ('G531F4', 'Ботинки',      'шт.', 6600.00, 1, 1, 1, 12, 'Ботинки женские зимние ROMER арт. 893167-01 Черный',                    NULL),
    ('J542F5', 'Тапочки',      'шт.',  500.00, 1, 1, 2, 13, 'Тапочки мужские Арт.70701-55-67син р.41',                               NULL),
    ('B431R5', 'Ботинки',      'шт.', 2700.00, 2, 4, 2,  2, 'Мужские кожаные ботинки',                                               NULL),
    ('P764G4', 'Туфли',        'шт.', 6800.00, 1, 6, 1, 15, 'Туфли женские, ARGO, размер 38',                                        NULL),
    ('C436G5', 'Ботинки',      'шт.',10200.00, 1, 5, 1, 15, 'Ботинки женские, ARGO, размер 40',                                      NULL),
    ('F427R5', 'Ботинки',      'шт.',11800.00, 2, 4, 1, 15, 'Ботинки на молнии с декоративной пряжкой FRAU',                         NULL),
    ('N457T5', 'Полуботинки',  'шт.', 4600.00, 1, 6, 1,  3, 'Полуботинки Ботинки черные зимние, мех',                               NULL),
    ('D364R4', 'Туфли',        'шт.',12400.00, 1, 1, 1, 16, 'Туфли Luiza Belly женские Kate-lazo черные из натуральной замши',       NULL),
    ('S326R5', 'Тапочки',      'шт.', 9900.00, 2, 6, 2, 17, 'Мужские кожаные тапочки "Профиль С.Дали"',                             NULL),
    ('L754R4', 'Полуботинки',  'шт.', 1700.00, 1, 1, 1,  2, 'Полуботинки kari женские WB2020SS-26, размер 38, цвет: черный',         NULL),
    ('M542T5', 'Кроссовки',    'шт.', 2800.00, 2, 4, 2, 18, 'Кроссовки мужские TOFA',                                               NULL),
    ('D268G5', 'Туфли',        'шт.', 4399.00, 2, 4, 1,  3, 'Туфли Rieker женские демисезонные, размер 36, цвет коричневый',         NULL),
    ('T324F5', 'Сапоги',       'шт.', 4699.00, 1, 6, 1,  2, 'Сапоги замша Цвет: синий',                                             NULL),
    ('K358H6', 'Тапочки',      'шт.',  599.00, 1, 4, 2, 20, 'Тапочки мужские синие р.41',                                           NULL),
    ('H535R5', 'Ботинки',      'шт.', 2300.00, 2, 4, 1,  2, 'Женские Ботинки демисезонные',                                         NULL)
ON CONFLICT (article) DO NOTHING;

INSERT INTO product_stock (product_id, size_id, quantity)
SELECT p.id, 5, v.qty
FROM (VALUES
    ('A112T4',  6),
    ('F635R4', 13),
    ('H782T5',  5),
    ('G783F5',  8),
    ('J384T6', 16),
    ('D572U8',  6),
    ('F572H7', 14),
    ('D329H3',  4),
    ('B320R5',  6),
    ('G432E4', 15),
    ('S213E3',  6),
    ('E482R4', 14),
    ('S634B5',  0),
    ('K345R4',  3),
    ('O754F4', 18),
    ('G531F4',  9),
    ('J542F5',  0),
    ('B431R5',  5),
    ('P764G4', 15),
    ('C436G5',  9),
    ('F427R5', 11),
    ('N457T5', 13),
    ('D364R4',  5),
    ('S326R5', 15),
    ('L754R4',  7),
    ('M542T5',  3),
    ('D268G5', 12),
    ('T324F5',  5),
    ('K358H6',  2),
    ('H535R5',  7)
) AS v(art, qty)
JOIN products p ON p.article = v.art
ON CONFLICT (product_id, size_id) DO UPDATE SET quantity = EXCLUDED.quantity;

INSERT INTO orders (id, user_id, point_id, order_date, delivery_date, pickup_code, status) VALUES
(1,  (SELECT id FROM users WHERE login = '1diph5e@tutanota.com'),
     1,  '2025-02-27', '2025-04-20', '901', 'Завершен'),
(2,  (SELECT id FROM users WHERE login = '94d5ous@gmail.com'),
     11, '2022-09-28', '2025-04-21', '902', 'Завершен'),
(3,  (SELECT id FROM users WHERE login = 'uth4iz@mail.com'),
     2,  '2025-03-21', '2025-04-22', '903', 'Завершен'),
(4,  (SELECT id FROM users WHERE login = 'yzls62@outlook.com'),
     11, '2025-02-20', '2025-04-23', '904', 'Завершен'),
(5,  (SELECT id FROM users WHERE login = '1diph5e@tutanota.com'),
     2,  '2025-03-17', '2025-04-24', '905', 'Завершен'),
(6,  (SELECT id FROM users WHERE login = '94d5ous@gmail.com'),
     15, '2025-03-01', '2025-04-25', '906', 'Завершен'),
(7,  (SELECT id FROM users WHERE login = 'uth4iz@mail.com'),
     3,  '2025-02-28', '2025-04-26', '907', 'Завершен'),
(8,  (SELECT id FROM users WHERE login = 'yzls62@outlook.com'),
     19, '2025-03-31', '2025-04-27', '908', 'Новый'),
(9,  (SELECT id FROM users WHERE login = '1diph5e@tutanota.com'),
     5,  '2025-04-02', '2025-04-28', '909', 'Новый'),
(10, (SELECT id FROM users WHERE login = '1diph5e@tutanota.com'),
     19, '2025-04-03', '2025-04-29', '910', 'Новый')
ON CONFLICT (id) DO NOTHING;

INSERT INTO order_items (order_id, product_id, size_id, quantity) VALUES
(1,  (SELECT id FROM products WHERE article = 'A112T4'), 5, 2),
(1,  (SELECT id FROM products WHERE article = 'F635R4'), 5, 2),
(2,  (SELECT id FROM products WHERE article = 'H782T5'), 5, 1),
(2,  (SELECT id FROM products WHERE article = 'G783F5'), 5, 1),
(3,  (SELECT id FROM products WHERE article = 'J384T6'), 5, 10),
(3,  (SELECT id FROM products WHERE article = 'D572U8'), 5, 10),
(4,  (SELECT id FROM products WHERE article = 'F572H7'), 5, 5),
(4,  (SELECT id FROM products WHERE article = 'D329H3'), 5, 4),
(5,  (SELECT id FROM products WHERE article = 'A112T4'), 5, 2),
(5,  (SELECT id FROM products WHERE article = 'F635R4'), 5, 2),
(6,  (SELECT id FROM products WHERE article = 'H782T5'), 5, 1),
(6,  (SELECT id FROM products WHERE article = 'G783F5'), 5, 1),
(7,  (SELECT id FROM products WHERE article = 'J384T6'), 5, 10),
(7,  (SELECT id FROM products WHERE article = 'D572U8'), 5, 10),
(8,  (SELECT id FROM products WHERE article = 'F572H7'), 5, 5),
(8,  (SELECT id FROM products WHERE article = 'D329H3'), 5, 4),
(9,  (SELECT id FROM products WHERE article = 'B320R5'), 5, 5),
(9,  (SELECT id FROM products WHERE article = 'G432E4'), 5, 1),
(10, (SELECT id FROM products WHERE article = 'S213E3'), 5, 5),
(10, (SELECT id FROM products WHERE article = 'E482R4'), 5, 5);

-- Корректировка автоинкремента для orders (имя последовательности изменено!)
SELECT setval('orders_id_seq', (SELECT MAX(id) FROM orders));