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
    v_unique_count integer;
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

    SELECT count(*), count(DISTINCT item.id)
    INTO v_item_count, v_unique_count
    FROM jsonb_to_recordset(p_items) AS item(id integer, qty integer);

    IF v_item_count = 0 OR v_item_count <> v_unique_count OR EXISTS (
        SELECT 1
        FROM jsonb_to_recordset(p_items) AS item(id integer, qty integer)
        WHERE item.id IS NULL OR item.qty IS NULL OR item.qty <= 0
    ) THEN
        RAISE EXCEPTION 'Cart items are invalid';
    END IF;

    PERFORM product.id
    FROM public.products AS product
    JOIN jsonb_to_recordset(p_items) AS item(id integer, qty integer)
      ON product.id = item.id
    WHERE product.archived IS FALSE
      AND product.stock >= item.qty
    ORDER BY product.id
    FOR UPDATE OF product;

    GET DIAGNOSTICS v_locked_count = ROW_COUNT;
    IF v_locked_count <> v_item_count THEN
        RAISE EXCEPTION 'An item is unavailable or has insufficient stock';
    END IF;

    SELECT
        string_agg(format('%s x %s', item.qty, product.name), ', ' ORDER BY product.id),
        round(sum(product.price::numeric * item.qty), 2)
    INTO v_items, v_total
    FROM public.products AS product
    JOIN jsonb_to_recordset(p_items) AS item(id integer, qty integer)
      ON product.id = item.id;

    UPDATE public.products AS product
    SET stock = product.stock - item.qty
    FROM jsonb_to_recordset(p_items) AS item(id integer, qty integer)
    WHERE product.id = item.id;

    INSERT INTO public.orders(customer, items, total)
    VALUES (btrim(p_customer), v_items, v_total)
    RETURNING id INTO v_order_id;

    RETURN QUERY SELECT v_order_id, v_total;
END;
$$;

REVOKE ALL ON FUNCTION public.checkout_order(text, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.checkout_order(text, jsonb) FROM anon, authenticated;
GRANT EXECUTE ON FUNCTION public.checkout_order(text, jsonb) TO service_role;
