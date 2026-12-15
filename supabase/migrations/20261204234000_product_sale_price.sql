ALTER TABLE public.products
    ADD COLUMN IF NOT EXISTS sale_price numeric
    CHECK (sale_price IS NULL OR (sale_price >= 0 AND sale_price < price));

CREATE OR REPLACE FUNCTION public.checkout_order(
    p_customer text,
    p_items jsonb
)
RETURNS TABLE(order_id bigint, total numeric)
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $$
DECLARE
    v_item_count integer;
    v_unique_line_count integer;
    v_product_count integer;
    v_locked_count integer;
    v_items text;
    v_total numeric;
    v_order_id bigint;
BEGIN
    IF p_customer IS NULL OR btrim(p_customer) = '' THEN
        RAISE EXCEPTION 'Customer is required';
    END IF;

    IF jsonb_typeof(p_items) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'Cart items must be an array';
    END IF;

    SELECT
        count(*),
        count(DISTINCT (
            item.id,
            coalesce(item.color, ''),
            coalesce(item.size, '')
        )),
        count(DISTINCT item.id)
    INTO v_item_count, v_unique_line_count, v_product_count
    FROM jsonb_to_recordset(p_items) AS item(
        id integer,
        qty integer,
        color text,
        size text
    );

    IF v_item_count = 0 OR v_item_count <> v_unique_line_count OR EXISTS (
        SELECT 1
        FROM jsonb_to_recordset(p_items) AS item(
            id integer,
            qty integer,
            color text,
            size text
        )
        WHERE item.id IS NULL OR item.qty IS NULL OR item.qty <= 0
    ) THEN
        RAISE EXCEPTION 'Cart items are invalid';
    END IF;

    PERFORM product.id
    FROM public.products AS product
    WHERE product.id IN (
        SELECT item.id
        FROM jsonb_to_recordset(p_items) AS item(
            id integer,
            qty integer,
            color text,
            size text
        )
    )
      AND product.archived IS FALSE
    ORDER BY product.id
    FOR UPDATE OF product;

    GET DIAGNOSTICS v_locked_count = ROW_COUNT;
    IF v_locked_count <> v_product_count THEN
        RAISE EXCEPTION 'An item is unavailable or has insufficient stock';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.products AS product
        JOIN jsonb_to_recordset(p_items) AS item(
            id integer,
            qty integer,
            color text,
            size text
        ) ON product.id = item.id
        WHERE CASE
            WHEN jsonb_typeof(product.size_options) = 'array'
                 AND jsonb_array_length(product.size_options) > 0
            THEN NOT EXISTS (
                SELECT 1
                FROM jsonb_array_elements(product.size_options) AS option(value)
                WHERE option.value->>'name' = coalesce(item.size, '')
                  AND CASE
                      WHEN jsonb_typeof(product.color_options) = 'array'
                           AND jsonb_array_length(product.color_options) > 0
                      THEN item.color IS NOT NULL
                           AND coalesce(
                               (
                                   option.value
                                       ->'color_stocks'
                                       ->>item.color
                               )::integer,
                               0
                           ) >= item.qty
                      ELSE coalesce(item.color, '') = ''
                           AND (option.value->>'stock')::integer >= item.qty
                  END
            )
            WHEN jsonb_typeof(product.color_options) = 'array'
                 AND jsonb_array_length(product.color_options) > 0
            THEN coalesce(item.size, '') <> ''
                 OR item.color IS NULL
                 OR NOT EXISTS (
                     SELECT 1
                     FROM jsonb_array_elements(product.color_options) AS option(value)
                     WHERE option.value->>'name' = item.color
                       AND (option.value->>'stock')::integer >= item.qty
                 )
            ELSE coalesce(item.color, '') <> ''
                 OR coalesce(item.size, '') <> ''
                 OR product.stock < item.qty
        END
    ) THEN
        RAISE EXCEPTION 'An item is unavailable or has insufficient stock';
    END IF;

    SELECT
        string_agg(
            format(
                '%s x %s%s',
                item.qty,
                product.name,
                CASE
                    WHEN coalesce(item.color, '') <> ''
                         AND coalesce(item.size, '') <> ''
                    THEN format(' (%s, Size %s)', item.color, item.size)
                    WHEN coalesce(item.color, '') <> ''
                    THEN format(' (%s)', item.color)
                    WHEN coalesce(item.size, '') <> ''
                    THEN format(' (Size %s)', item.size)
                    ELSE ''
                END
            ),
            ', '
            ORDER BY product.id, item.color, item.size
        ),
        round(sum(coalesce(product.sale_price, product.price)::numeric * item.qty), 2)
    INTO v_items, v_total
    FROM public.products AS product
    JOIN jsonb_to_recordset(p_items) AS item(
        id integer,
        qty integer,
        color text,
        size text
    ) ON product.id = item.id;

    WITH decremented_sizes AS (
        SELECT
            product.id,
            jsonb_agg(
                CASE
                    WHEN jsonb_typeof(product.color_options) = 'array'
                         AND jsonb_array_length(product.color_options) > 0
                    THEN jsonb_set(
                        size_option.value,
                        '{color_stocks}',
                        coalesce(
                            (
                                SELECT jsonb_object_agg(
                                    color_stock.color_name,
                                    to_jsonb(
                                        color_stock.current_stock::integer
                                        - coalesce(
                                            (
                                                SELECT sum(item.qty)
                                                FROM jsonb_to_recordset(p_items) AS item(
                                                    id integer,
                                                    qty integer,
                                                    color text,
                                                    size text
                                                )
                                                WHERE item.id = product.id
                                                  AND item.size = size_option.value->>'name'
                                                  AND item.color = color_stock.color_name
                                            ),
                                            0
                                        )
                                    )
                                )
                                FROM jsonb_each_text(
                                    size_option.value->'color_stocks'
                                ) AS color_stock(color_name, current_stock)
                            ),
                            '{}'::jsonb
                        ),
                        true
                    )
                    ELSE jsonb_set(
                        size_option.value,
                        '{stock}',
                        to_jsonb(
                            (size_option.value->>'stock')::integer
                            - coalesce(
                                (
                                    SELECT sum(item.qty)
                                    FROM jsonb_to_recordset(p_items) AS item(
                                        id integer,
                                        qty integer,
                                        color text,
                                        size text
                                    )
                                    WHERE item.id = product.id
                                      AND item.size = size_option.value->>'name'
                                      AND coalesce(item.color, '') = ''
                                ),
                                0
                            )
                        ),
                        true
                    )
                END
                ORDER BY size_option.ordinality
            ) AS size_options
        FROM public.products AS product
        CROSS JOIN LATERAL jsonb_array_elements(product.size_options)
            WITH ORDINALITY AS size_option(value, ordinality)
        WHERE product.id IN (
            SELECT item.id
            FROM jsonb_to_recordset(p_items) AS item(
                id integer,
                qty integer,
                color text,
                size text
            )
        )
        GROUP BY product.id
    )
    UPDATE public.products AS product
    SET
        size_options = decremented_sizes.size_options,
        color_options = CASE
            WHEN jsonb_typeof(product.color_options) = 'array'
                 AND jsonb_array_length(product.color_options) > 0
            THEN (
                SELECT jsonb_agg(
                    jsonb_set(
                        color_option.value,
                        '{stock}',
                        to_jsonb(
                            coalesce(
                                (
                                    SELECT sum(
                                        (
                                            size_option.value
                                                ->'color_stocks'
                                                ->>(color_option.value->>'name')
                                        )::integer
                                    )
                                    FROM jsonb_array_elements(
                                        decremented_sizes.size_options
                                    ) AS size_option(value)
                                ),
                                0
                            )::integer
                        ),
                        true
                    )
                    ORDER BY color_option.ordinality
                )
                FROM jsonb_array_elements(product.color_options)
                    WITH ORDINALITY AS color_option(value, ordinality)
            )
            ELSE product.color_options
        END,
        stock = (
            SELECT coalesce(
                sum(
                    CASE
                        WHEN jsonb_typeof(product.color_options) = 'array'
                             AND jsonb_array_length(product.color_options) > 0
                        THEN (
                            SELECT coalesce(sum(color_stock.current_stock::integer), 0)
                            FROM jsonb_each_text(
                                size_option.value->'color_stocks'
                            ) AS color_stock(color_name, current_stock)
                        )
                        ELSE (size_option.value->>'stock')::integer
                    END
                ),
                0
            )::integer
            FROM jsonb_array_elements(decremented_sizes.size_options)
                AS size_option(value)
        )
    FROM decremented_sizes
    WHERE product.id = decremented_sizes.id;

    UPDATE public.products AS product
    SET
        color_options = (
            SELECT jsonb_agg(
                CASE
                    WHEN item.color IS NOT NULL THEN jsonb_set(
                        option.value,
                        '{stock}',
                        to_jsonb(
                            (option.value->>'stock')::integer - item.qty
                        )
                    )
                    ELSE option.value
                END
                ORDER BY option.ordinality
            )
            FROM jsonb_array_elements(product.color_options)
                WITH ORDINALITY AS option(value, ordinality)
            LEFT JOIN jsonb_to_recordset(p_items) AS item(
                id integer,
                qty integer,
                color text,
                size text
            ) ON item.id = product.id
             AND item.color = option.value->>'name'
        ),
        stock = (
            SELECT coalesce(
                sum(
                    (option.value->>'stock')::integer - coalesce(item.qty, 0)
                ),
                0
            )
            FROM jsonb_array_elements(product.color_options) AS option(value)
            LEFT JOIN jsonb_to_recordset(p_items) AS item(
                id integer,
                qty integer,
                color text,
                size text
            ) ON item.id = product.id
             AND item.color = option.value->>'name'
        )
    WHERE product.id IN (
        SELECT item.id
        FROM jsonb_to_recordset(p_items) AS item(
            id integer,
            qty integer,
            color text,
            size text
        )
    )
      AND (
          jsonb_typeof(product.size_options) IS DISTINCT FROM 'array'
          OR jsonb_array_length(product.size_options) = 0
      )
      AND jsonb_typeof(product.color_options) = 'array'
      AND jsonb_array_length(product.color_options) > 0;

    UPDATE public.products AS product
    SET stock = product.stock - item.quantity
    FROM (
        SELECT item.id, sum(item.qty) AS quantity
        FROM jsonb_to_recordset(p_items) AS item(
            id integer,
            qty integer,
            color text,
            size text
        )
        WHERE coalesce(item.color, '') = ''
          AND coalesce(item.size, '') = ''
        GROUP BY item.id
    ) AS item
    WHERE product.id = item.id
      AND (
          jsonb_typeof(product.size_options) IS DISTINCT FROM 'array'
          OR jsonb_array_length(product.size_options) = 0
      )
      AND (
          jsonb_typeof(product.color_options) IS DISTINCT FROM 'array'
          OR jsonb_array_length(product.color_options) = 0
      );

    INSERT INTO public.orders(customer, items, total)
    VALUES (btrim(p_customer), v_items, v_total)
    RETURNING id INTO v_order_id;

    RETURN QUERY SELECT v_order_id, v_total;
END;
$$;

REVOKE ALL ON FUNCTION public.checkout_order(text, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.checkout_order(text, jsonb) FROM anon, authenticated;
GRANT EXECUTE ON FUNCTION public.checkout_order(text, jsonb) TO service_role;
