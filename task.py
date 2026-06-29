import os
import sqlite3
import json
from datetime import datetime

def init_db(db_path="index.db"):
    #Создаёт таблицу для хранения индекса, если её нет
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE,
            name TEXT,
            size INTEGER,
            scan_date TEXT
        )
    ''')

    conn.commit()
    conn.close()


def save_index(files, db_path="index.db"):
    #Сохраняет результат сканирования в БД
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Получаем текущую дату
    scan_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Очищаем старые данные (чтобы хранить только актуальный индекс)
    cursor.execute("DELETE FROM files")

    # Вставляем новые данные
    for file in files:
        cursor.execute('''
            INSERT INTO files (path, name, size, scan_date)
            VALUES (?, ?, ?, ?)
        ''', (file['path'], file['name'], file['size'], scan_date))

    conn.commit()
    conn.close()
    print(f"✅ Индекс сохранён в БД (время сканирования: {scan_date})")


def get_previous_index(db_path="index.db"):
    #Загружает предыдущий индекс из БД
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute('SELECT path, name, size, scan_date FROM files')
    rows = cursor.fetchall()

    conn.close()

    if not rows:
        return None, None

    files = []
    for row in rows:
        files.append({
            'path': row[0],
            'name': row[1],
            'size': row[2]
        })

    scan_date = rows[0][3] if rows else None
    return files, scan_date


def get_last_scan_date(db_path="index.db"):
    #Получает дату последнего сканирования
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute('SELECT scan_date FROM files LIMIT 1')
    row = cursor.fetchone()

    conn.close()
    return row[0] if row else None

def scan_folder(folder_path):
    #Сканирует папку и возвращает список файлов
    files = []

    for root, dirs, filenames in os.walk(folder_path):
        for filename in filenames:
            full_path = os.path.join(root, filename)

            try:
                size = os.path.getsize(full_path)
                files.append({
                    'path': full_path,
                    'name': filename,
                    'size': size
                })
            except:
                continue

    return files


def format_size(size):
    #Форматирует размер в удобный вид
    if size >= 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024 * 1024):.2f} ГБ"
    elif size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.2f} МБ"
    elif size >= 1024:
        return f"{size / 1024:.2f} КБ"
    else:
        return f"{size} байт"


#СРАВНЕНИЕ ИЗМЕНЕНИЙ

def compare_indexes(old_files, new_files):
    #Сравнивает два индекса и возвращает изменения
    if old_files is None:
        return {
            'added': new_files,
            'deleted': [],
            'modified': []
        }

    old_paths = {f['path']: f for f in old_files}
    new_paths = {f['path']: f for f in new_files}

    added = []
    deleted = []
    modified = []

    # Находим добавленные файлы
    for path in new_paths:
        if path not in old_paths:
            added.append(new_paths[path])

    # Находим удалённые файлы
    for path in old_paths:
        if path not in new_paths:
            deleted.append(old_paths[path])

    # Находим изменённые файлы (размер поменялся)
    for path in new_paths:
        if path in old_paths:
            if new_paths[path]['size'] != old_paths[path]['size']:
                modified.append({
                    'path': path,
                    'old_size': old_paths[path]['size'],
                    'new_size': new_paths[path]['size'],
                    'name': new_paths[path]['name']
                })

    return {
        'added': added,
        'deleted': deleted,
        'modified': modified
    }


def print_changes(changes):
    # Выводит изменения на экран
    print("\n" + "=" * 50)
    print("📊 ИЗМЕНЕНИЯ МЕЖДУ ЗАПУСКАМИ")
    print("=" * 50)

    # Добавленные файлы
    if changes['added']:
        print(f"\n➕ ДОБАВЛЕНЫ ({len(changes['added'])}):")
        for f in changes['added']:
            print(f"   {f['name']} - {f['path']} ({format_size(f['size'])})")
    else:
        print("\n➕ Добавленных файлов нет")

    # Удалённые файлы
    if changes['deleted']:
        print(f"\n➖ УДАЛЕНЫ ({len(changes['deleted'])}):")
        for f in changes['deleted']:
            print(f"   {f['name']} - {f['path']} ({format_size(f['size'])})")
    else:
        print("\n➖ Удалённых файлов нет")

    # Изменённые файлы
    if changes['modified']:
        print(f"\n🔄 ИЗМЕНЕНЫ ({len(changes['modified'])}):")
        for f in changes['modified']:
            old = format_size(f['old_size'])
            new = format_size(f['new_size'])
            print(f"   {f['name']} - {f['path']} ({old} → {new})")
    else:
        print("\n🔄 Изменённых файлов нет")

    print("\n" + "=" * 50)


#ОСНОВНАЯ ФУНКЦИЯ

def main():
    # Путь к папке
    folder_path = r"D:\tested"

    # Проверяем, существует ли папка
    if not os.path.exists(folder_path):
        print(f"❌ Ошибка: папка '{folder_path}' не найдена!")
        return

    # Инициализируем БД
    init_db()

    # Получаем предыдущий индекс из БД
    old_files, last_scan_date = get_previous_index()

    if last_scan_date:
        print(f"📅 Последнее сканирование: {last_scan_date}")
    else:
        print("📅 Это первое сканирование (индекс пуст)")

    # Сканируем папку
    print(f"🔍 Сканирование папки: {folder_path}")
    new_files = scan_folder(folder_path)

    if len(new_files) == 0:
        print("⚠️ В папке нет файлов!")
        return

    #СТАТИСТИКА
    total_size = sum(f['size'] for f in new_files)

    folders = set()
    for f in new_files:
        folders.add(os.path.dirname(f['path']))

    print(f"\n📁 Файлов: {len(new_files)}")
    print(f"📊 Общий размер: {format_size(total_size)}")
    print(f"📂 Папок: {len(folders)}")

    #СРАВНЕНИЕ С ПРЕДЫДУЩИМ ИНДЕКСОМ
    if old_files is not None:
        changes = compare_indexes(old_files, new_files)
        print_changes(changes)
    else:
        print("\n📌 Это первое сканирование. Для сравнения нужен предыдущий индекс.")
        print("   Запустите программу ещё раз после изменений в папке.")

    #СОХРАНЯЕМ НОВЫЙ ИНДЕКС
    save_index(new_files)

    #ВЫВОД СПИСКА ФАЙЛОВ (по желанию)
    show_files = input("\nПоказать полный список файлов? (д/н): ").lower()
    if show_files in ['д', 'да', 'y', 'yes']:
        print("\n📄 СПИСОК ФАЙЛОВ:")
        for f in new_files:
            print(f"   {f['name']} - {f['path']} ({format_size(f['size'])})")


#ЗАПУСК

if __name__ == "__main__":
    main()