from flask import Flask, render_template, request, redirect, url_for, send_file
import mysql.connector  
import pandas as pd

app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(
        host='localhost',
        user='root',
        password='',
        database='smart_stock_db'
    )

@app.route('/')
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT SUM(s.quantity * p.price) AS total_gain 
        FROM sales s JOIN products p ON s.product_id = p.id
    """)
    row_gain = cursor.fetchone()
    total_gain = row_gain['total_gain'] if row_gain and row_gain['total_gain'] else 0
    
    cursor.execute("""
        SELECT p.name, SUM(s.quantity) AS total_qty 
        FROM sales s JOIN products p ON s.product_id = p.id 
        GROUP BY p.id ORDER BY total_qty DESC LIMIT 1
    """)
    best_product = cursor.fetchone()
    best_selling = best_product['name'] if best_product else "Aucun"
    
    cursor.execute("SELECT COUNT(*) AS critical_count FROM products WHERE stock <= 5")
    critical_count = cursor.fetchone()['critical_count']
    
    cursor.close()
    conn.close()
    return render_template('dashboard.html', total_gain=total_gain, best_selling=best_selling, critical_count=critical_count)

@app.route('/products')
def products():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM products")
    all_products = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('products.html', products=all_products)

@app.route('/add', methods=['POST'])
def add_product():
    name = request.form['name'].strip()
    stock = int(request.form['stock'])
    price = float(request.form['price'])
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT id FROM products WHERE name = %s", (name,))
    existing = cursor.fetchone()
    
    if existing:
        cursor.execute("UPDATE products SET stock = stock + %s WHERE id = %s", (stock, existing['id']))
    else:
        cursor.execute("INSERT INTO products (name, stock, price) VALUES (%s, %s, %s)", (name, stock, price))
        
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('products'))

@app.route('/update_price/<int:id>', methods=['POST'])
def update_price(id):
    new_price = float(request.form['price'])
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE products SET price = %s WHERE id = %s", (new_price, id))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('products'))

@app.route('/sell/<int:id>', methods=['POST'])
def sell_product(id):
    qty_to_sell = int(request.form['quantity'])
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT stock FROM products WHERE id = %s", (id,))
    product = cursor.fetchone()
    
    if product and product['stock'] >= qty_to_sell:
        cursor.execute("UPDATE products SET stock = stock - %s WHERE id = %s", (qty_to_sell, id))
        cursor.execute("INSERT INTO sales (product_id, quantity) VALUES (%s, %s)", (id, qty_to_sell))
        conn.commit()
        
    cursor.close()
    conn.close()
    return redirect(url_for('products'))

# 6. المسح النهائي
@app.route('/delete/<int:id>')
def delete_product(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM products WHERE id = %s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('products'))

@app.route('/export_excel')
def export_excel():
    conn = get_db_connection()
    query = """
        SELECT p.name AS 'Nom Produit', s.quantity AS 'Quantité Vendue', 
               p.price AS 'Prix Unitaire (DH)', (s.quantity * p.price) AS 'Total Gain (DH)', 
               s.sale_date AS 'Date de Vente'
        FROM sales s JOIN products p ON s.product_id = p.id
    """
    # Pandas كتقدر تقرا الـ connection ديال mysql.connector عادي جداً
    df = pd.read_sql(query, conn)
    conn.close()
    
    file_path = "Rapport_Ventes_Moja_Stock.xlsx"
    df.to_excel(file_path, index=False)
    return send_file(file_path, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)