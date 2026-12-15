ALTER TABLE public.products
    ADD COLUMN IF NOT EXISTS created_at timestamptz;

ALTER TABLE public.products
    ALTER COLUMN created_at SET DEFAULT now();
