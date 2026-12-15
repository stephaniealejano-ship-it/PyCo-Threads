# PyCoThreads

## Supabase Auth setup

- Create and confirm accounts in Supabase Auth. The app accepts existing email/password accounts only; it has no public sign-up flow.
- Authentication role is read from the Supabase user's `app_metadata.role`. Set it to `admin` for administrators. Users without that value are treated as customers.
- Set `SUPABASE_URL` and `SUPABASE_KEY` in the project `.env` file. Keep that file private and out of source control.
- Supabase access and refresh tokens are stored in server-only Reflex state, refreshed when needed, and revoked on logout.

## Product image uploads

- In the Supabase SQL Editor, run `supabase/migrations/20261203120000_product_images.sql` and then `supabase/migrations/20261203150000_product_image_gallery.sql`. The first creates the public `product-images` bucket and limits uploads to authenticated admins; the second adds a gallery column and admin-only image deletion.
- If the first migration was already applied for single-image uploads, apply only the gallery migration.
- Apply `supabase/migrations/20261203190000_product_image_avif.sql` after the product image migrations to allow AVIF uploads in the existing bucket.
- Admins can add any number of JPG, PNG, WebP, or AVIF images (up to 5 MB each) while adding or editing a product. Save the product to publish the gallery in the customer shop.

## Product size variants

- Apply `supabase/migrations/20261203180000_product_color_variants.sql` before `supabase/migrations/20261203200000_product_size_variants.sql`. The size migration adds size-level stock and updates checkout to validate and decrement each size/color combination.
- In Add/Update Item, select the sizes offered. Set stock per size, or per size and color when the item has color options. Sold-out sizes are crossed out and disabled in the shop.
- Use Add photo under each color in Add/Update Item for a color-specific photo. These photos are separate from Product Gallery, which is for general product images. Customers can click a color swatch in the shop to preview its assigned photo.

## Product sale pricing

- After applying the product size-variant migration, run `supabase/migrations/20261204234000_product_sale_price.sql` in the Supabase SQL Editor.
- In Add/Update Item, enter an optional sale price below the regular price. Leave it blank to end the sale. Sale prices apply to every size and color; the shop and cart show the regular price crossed out, and checkout uses the sale price.

## New product badge

- Before adding products, apply `supabase/migrations/20261204021500_product_created_at.sql` in the Supabase SQL Editor. It adds the creation timestamp used by the shop's new-item label.
- Products added after the migration display a **NEW IN** label in the shop for seven days. Existing products keep a null timestamp and will not be marked new automatically.