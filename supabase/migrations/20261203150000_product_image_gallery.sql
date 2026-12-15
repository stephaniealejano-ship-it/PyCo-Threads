alter table public.products
    add column if not exists image_urls text[] not null default array[]::text[];

update public.products
set image_urls = array[image_url]
where image_url is not null
    and coalesce(array_length(image_urls, 1), 0) = 0;

drop policy if exists "Admins can delete product images" on storage.objects;
create policy "Admins can delete product images"
on storage.objects
for delete
to authenticated
using (
    bucket_id = 'product-images'
    and (auth.jwt() -> 'app_metadata' ->> 'role') = 'admin'
);
