"""
Minimal synthetic PostgreSQL fixture seeder for GitHub Actions CI.
Runs only when the Olist orders table is empty (never modifies a populated database).
"""
import os
import psycopg


def seed_if_empty() -> None:
    conn = psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "aurora"),
        user=os.environ.get("POSTGRES_USER", "aurora_owner"),
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM orders")
            count = cur.fetchone()[0]
            if count > 0:
                print(f"CI seed skipped: orders already populated ({count} rows).")
                return

            cur.execute(
                "INSERT INTO product_category_name_translation (product_category_name, product_category_name_english) "
                "VALUES ('beleza_saude', 'health_beauty') ON CONFLICT DO NOTHING"
            )
            cur.execute(
                "INSERT INTO geolocation (geolocation_zip_code_prefix, geolocation_lat, geolocation_lng, geolocation_city, geolocation_state) "
                "VALUES ('01001', -23.55, -46.63, 'sao paulo', 'SP')"
            )
            cur.execute(
                "INSERT INTO sellers (seller_id, seller_zip_code_prefix, seller_city, seller_state) "
                "VALUES ('ci_seller_1', '01001', 'sao paulo', 'SP') ON CONFLICT DO NOTHING"
            )
            cur.execute(
                "INSERT INTO products (product_id, product_category_name, product_name_lenght, product_description_lenght, product_photos_qty, product_weight_g, product_length_cm, product_height_cm, product_width_cm) "
                "VALUES ('ci_prod_1', 'beleza_saude', 20, 50, 1, 500, 20, 10, 15) ON CONFLICT DO NOTHING"
            )

            ts = "2018-05-01 12:00:00+00"
            for i in range(1, 13):
                cid = f"ci_cust_{i}"
                oid = f"ci_order_{i}"
                cur.execute(
                    "INSERT INTO customers (customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state) "
                    "VALUES (%s, %s, '01001', 'sao paulo', 'SP') ON CONFLICT DO NOTHING",
                    (cid, f"ci_uniq_{i}"),
                )
                cur.execute(
                    "INSERT INTO orders (order_id, customer_id, order_status, order_purchase_timestamp, order_approved_at, order_delivered_carrier_date, order_delivered_customer_date, order_estimated_delivery_date) "
                    "VALUES (%s, %s, 'delivered', %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    (oid, cid, ts, ts, ts, ts, ts),
                )
                cur.execute(
                    "INSERT INTO order_items (order_id, order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value) "
                    "VALUES (%s, 1, 'ci_prod_1', 'ci_seller_1', %s, 100.00, 15.00) ON CONFLICT DO NOTHING",
                    (oid, ts),
                )
                cur.execute(
                    "INSERT INTO order_payments (order_id, payment_sequential, payment_type, payment_installments, payment_value) "
                    "VALUES (%s, 1, 'credit_card', 1, 115.00) ON CONFLICT DO NOTHING",
                    (oid,),
                )
                cur.execute(
                    "INSERT INTO order_reviews (review_id, order_id, review_score, review_comment_title, review_comment_message, review_creation_date, review_answer_timestamp) "
                    "VALUES (%s, %s, 5, NULL, NULL, %s, %s) ON CONFLICT DO NOTHING",
                    (f"ci_rev_{i}", oid, ts, ts),
                )
        conn.commit()
        print("CI seed complete: 12 synthetic Olist orders and related fixtures inserted.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_if_empty()
