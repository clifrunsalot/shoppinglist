# Shopping List

This is a small Flask app for managing a grocery list with Postgres, Flask-SQLAlchemy, Flask-Migrate, and Flask-Login. Local development runs through Docker Compose.

Quick start

1. Copy the example env file:

```bash
cp .env.example .env
```

2. Build and run with Docker Compose:

```bash
docker-compose up --build
```

3. Create the first administrator from the web container:

```bash
docker-compose run --rm web flask create-user you@example.com --admin
```

4. Open http://localhost:8000 and sign in.

Notes
- The Postgres seed SQL lives in `db/init/init.sql` and runs only the first time the `db_data` volume is created.
- Changes to `db/init/init.sql` do not update an existing database volume. To reinitialize from seed data, run `docker-compose down -v` and then `docker-compose up --build`.
- The app expects DB env vars from `.env`.
- The app requires a real `SECRET_KEY` in every environment. Set `SESSION_COOKIE_SECURE=true` when running behind HTTPS.
- If your cloud provider gives you a single `DATABASE_URL`, the app prefers that over the individual `DB_*` variables.

Updating a running app

Apply schema migrations before restarting code that uses new database fields:

```bash
docker-compose run --rm web flask db upgrade
docker-compose restart web
```

Refresh the browser after restarting to load the updated interface. If dependencies or the Docker image changed, rebuild with `docker-compose up -d --build web` instead.

Testing

The repository includes a small pytest suite for the Flask API and price parsing helpers. The tests create a temporary SQLite database through the app factory, so they do not require Docker Compose or a running Postgres container.

Install dependencies and run the unit tests with:

```bash
pip install -r requirements.txt
python -m pytest
```

To install the browser runtime for UI regressions, run:

```bash
python -m playwright install chromium
```

To run the Playwright regression for the item store-selection persistence bug, run:

```bash
python -m pytest tests/test_ui_store_persistence.py
```

Purchase history

- Check purchased items, then use **Confirm Purchases** in the header at the end of each store visit. The active store filter limits capture to that store's unrecorded checked items.
- With **All stores** selected, capture includes all unrecorded checked items. Category and text-search filters do not limit capture.
- The confirmation dialog shows item names and an **Undo** button that unchecks and excludes an item. Set the store and price in Item Details before confirming; history snapshots keep the current values.
- **Close** leaves the remaining items unrecorded. **Record Purchases** is disabled if every item has been undone.
- Recorded items remain checked and display a green receipt icon. Uncheck and check again to record a new purchase cycle.
- **Import Most Purchased** in Settings adds missing items confirmed on at least two distinct local purchase dates. Existing items are preserved; same-day confirmations do not increase the qualifying date count.
- One distinct date does not qualify; two or three distinct dates do. The threshold is based on dates, not the number of store visits or checkbox changes.
- History is shared within the household. Items are grouped by default-template identity when linked, otherwise by normalized name; changing stores does not create a separate most-purchased item.
- Each confirmation stores immutable snapshots of item attributes, including name, quantity, unit, category, price, store ID/name, photo reference, original creation time, sort order, checked state, and source IDs/version. The batch records the confirming user, UTC timestamp, and local purchase date derived from the confirming device's timezone offset.
- Editing or deleting the current item does not change its history. Imports use the latest snapshot for each qualifying item, add it unchecked, and skip existing matches by template or normalized name without overwriting their details. Missing stores/templates are not recreated.
- Confirmation requires connectivity and synchronized edits. Lost-response retries use **Retry Purchase Confirmation** and reuse the saved capture request to avoid recording purchases twice. Undo is disabled during a saved-request retry because the capture may already have succeeded.

Apply the purchase-history schema migration before running the updated app:

```bash
docker-compose run --rm web flask db upgrade
```

Back up the full database before a downgrade: reversing the purchase-history migration drops its history tables and the current purchase markers.

Focused purchase-history regressions:

```bash
python -m pytest tests/test_main.py tests/test_ui_store_persistence.py -k 'purchase'
python -m pytest tests/test_ui_store_persistence.py tests/test_offline_support.py -k 'header_compacts or purchased_cycle_reset or checked_state_survives_offline_reload_and_syncs'
```

To generate coverage output, run:

```bash
python -m pytest --cov=app --cov-report=term --cov-report=xml --cov-report=html
```

That command writes:
- terminal coverage output
- `coverage.xml` for CI tooling
- `htmlcov/index.html` for a browsable HTML report

The current tests cover:
- `parse_price()` normalization and rounding behavior
- login and unauthorized access handling
- `/api/items` create, list, update, and delete flows
- validation for missing item names
- per-user data isolation for items and stores
- `/api/stores` duplicate-name protection
- clearing `store_id` references when a store is deleted
- browser-level persistence of store selection when switching between items
- purchase snapshots, per-store captures, retry safety, and checked-cycle resets
- most-purchased qualification over one, two, and three distinct days, including same-day exclusions and duplicate-safe imports
- mobile header sizing, accessible cart logout, confirmation cancellation, and offline-cache preservation

Authentication

- The cart icon at the top-left of the grocery list is the **Log out** control. It has an accessible label and tooltip, and asks for confirmation before signing out. Cancel leaves the session and cached offline list unchanged.
- On mobile, the compact header places purchase controls beside the title, with the account email and clock below. The redundant **Signed in** label and standalone logout button have been removed.
- The login page now includes a self-signup request form.
- Pending users cannot sign in until an administrator approves the request.
- Administrators can approve users from the in-app admin dashboard and generate a temporary password.
- The first administrator can be created with `flask create-user EMAIL --admin`.
- The login page is served at `/login`.
- HTML routes redirect unauthenticated users to the login page.
- JSON API routes return `401` with `{"error": "authentication required"}` when the session is missing.
- Items, stores, and purchase history are scoped to the current household. Members share their household's list; other households cannot access it.

User Guide

- Open **Help & User Guide** from Settings. **Search guide topics** filters topic titles and descriptions without leaving the page and automatically expands matching topics.
- Search ignores case and extra whitespace. **Clear** or Escape restores all topics and their previous expanded state; an empty-results message appears when nothing matches.

Offline shopping

- Open the grocery list online before shopping so the app shell and list are saved on the device.
- While offline, item check/uncheck actions are saved locally in browser storage and shown as pending until the server confirms them.
- Pending checks sync when the app is open and the service becomes reachable, including when the page regains focus or is reopened. iOS may suspend a closed browser app, so background sync is not guaranteed to run immediately.
- If another device changed an item while this device was offline, the last check/uncheck action made on this device is retried against the latest item version.
- Photos for the loaded list are saved on the device when available. Wait for photo saving to finish before going offline; the app warns if a photo could not be cached.
- Add, replace, or remove item photos offline; changes remain on the device until synced. If another device changed the same photo, choose whether to overwrite it or keep the server photo. Other edits still require a connection.
- Device/browser storage can be cleared or evicted. The server remains the source of truth, so do not treat an unsynced local change as backed up until the app reports sync complete.

Administration and defaults

- Administrators can open `/admin` to approve users, deactivate/reactivate accounts, generate temporary passwords, edit the default grocery list, and review the audit log.
- The default grocery list is stored as editable templates in the database, not as live user items.
- New users receive a copied personal grocery list and default stores when their account is approved or created by the CLI.
- Users can edit their copied items and stores freely after approval.
- Users can choose their own theme from the main grocery list UI. Administrators set only the default theme for new accounts.
- A signed-in user can select an item that is not already on the default list and choose **Add to default list** in Item Details. The action is hidden for default items and disappears after a successful contribution or selection of an existing default; feedback remains visible.
  The app reports existing defaults by name, ignoring case, punctuation, and word order.
  Close spelling matches are offered for review: choose an existing default, cancel, or explicitly add a distinct item.
  Shared words allow broader spelling suggestions, such as **ice brick** versus **ice block**;
  these still require your choice and are not automatically treated as duplicates.
  This is spelling matching, not synonym detection. Choosing an existing default renames
  and links your selected item while retaining its other details. If that default is already
  in your household list, confirmation is required to remove the selected duplicate;
  the existing item's details are kept unchanged. Other households are not modified.
- Use **Settings > View Default Items** or **Add Item > From Defaults** to browse the
  shared catalog. The catalog refreshes each time it opens, including additions from other users.
- New contributions copy the saved name, quantity, unit, category, and associated default store
  (when available), including the item's photo, but not price or checked state. As with admin-created defaults,
  they are distributed to active, approved accounts and recorded in the audit log.
- Default distribution and imports reuse items across the current household, so multiple
  members do not receive separate copies of the same default. Linking an existing,
  unlinked item preserves its details. Previously created duplicates are not automatically
  deleted; use the existing-default confirmation flow to resolve them deliberately.
- A star in the shopping list marks items linked to a default or matching a default's name
  under the same case, punctuation, and word-order rules used when contributing defaults.
  Offline, the indicator reflects the most recently saved list.
- Default photos appear in the default catalog and are inherited when creating or importing
  items from defaults. Existing personal photos are not overwritten on import. Removing or
  replacing the original item's photo does not remove the saved default photo.
  Adding an existing default again can fill its missing photo, but never replaces an existing default photo.
- In the admin dashboard, open a default item, choose a photo from the device, and select
  **Save Item** to add or replace the default photo. This does not overwrite existing item photos.
- New photos are stored in the database and included in full database backups. Replaced and deleted photo records are retained, so database storage and backups can grow.
- Downgrading the photo migration drops the photo table and permanently removes its contents; restore from a full backup if necessary.
- Older photos may still be files under `app/static/uploads/items`. After upgrading the database, back up both the database and that directory, then run `flask import-legacy-photos` on a host where those files exist. The command keeps files, updates shared references, and reports missing files; restore missing files from backup and rerun it, or re-upload them. Render's ephemeral filesystem may already have lost older files.
- Uploads are resized on the server (Pillow) to at most 1280px JPEG plus a 256px thumbnail, served with `?size=thumb`. JPEGs are decoded at reduced scale to keep memory low on small instances. Existing photos can be converted with `flask normalize-photos`, which overwrites originals, so take a database backup first. Undecodable uploads, and PNG/WebP images over 25 megapixels, are stored unchanged without a thumbnail.
- `flask audit-photos` lists items, default items, and purchase snapshots whose photo file or database record is missing. The admin dashboard also flags default items with missing photos so they can be re-uploaded; re-uploading a default photo repoints list items that shared the old photo URL.
- The browser app prefetches photo thumbnails into the `shopping-list-photos-v1` cache so they display offline, and resizes large images before upload.
- Defaults-only exports contain photo URLs, not the database photo records; retain a full database backup too.
- Tap an item's photo icon to select an image from your device's photo library or files.
  To change an existing image, tap it and choose **Replace**. The picker does not force
  camera capture; available library/camera options depend on the device and browser.
  Supported images are JPG, PNG, and WebP. On the shopping list, images up to 30 MB are resized
  in the browser before upload; uploads themselves (including admin uploads) are limited to 5 MB.

Cloud hosting

The app is now production-ready enough for a managed platform such as Render or Railway:

1. Provision a managed Postgres database.
2. Set `DATABASE_URL`, `SECRET_KEY`, and `SESSION_COOKIE_SECURE=true` in the platform environment.
3. Deploy the container from this repository.
4. Run migrations with `flask db upgrade`.
5. Create the first authorized user with `flask create-user you@example.com`.
6. Visit the service URL over HTTPS and sign in.

The Docker image now serves the app with Gunicorn, which is appropriate for cloud deployment.
Run the migration before starting code that uses database photos. To import old photos, run
`flask import-legacy-photos` only in an environment that has the old upload files; it cannot
recover files already missing from the host.

After deploying the photo resizing change on Render, back up the database, then run from the
Render Shell: `flask db upgrade`, `flask normalize-photos`, and `flask audit-photos`. Re-upload any
photos the audit or the admin dashboard reports as missing.

Restore runbook

- For a lightweight owner-operated backup and restore process, see docs/small-app-restore-runbook.md.
- Helper scripts for default-template backup and restore are in scripts/backup-defaults.sh and scripts/restore-defaults.sh.

Database migrations

Run migrations from the `web` container:

```bash
# generate a migration after model changes
docker-compose run --rm web flask db migrate -m "message"

# apply migrations to the database
docker-compose run --rm web flask db upgrade
```
