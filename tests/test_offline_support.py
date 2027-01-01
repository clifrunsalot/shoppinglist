import json
import time
import base64
import io

import pytest

from app.db import db
from app.models import DefaultItemTemplate, Item


PHOTO = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aE1sAAAAASUVORK5CYII='
)


def wait_for_async(page, expression, arg=None, timeout=10):
    # page.wait_for_function treats a returned Promise as truthy, so poll async checks explicitly.
    deadline = time.monotonic() + timeout
    while not page.evaluate(expression, arg):
        if time.monotonic() > deadline:
            raise AssertionError(f'Timed out waiting for: {expression}')
        page.wait_for_timeout(100)


def test_purchased_cycle_reset_survives_offline_toggles(
    browser_page, live_server, create_user, app,
):
    from datetime import datetime

    expect = pytest.importorskip('playwright.sync_api').expect
    user = create_user('offline-purchase-cycle@example.com')
    with app.app_context():
        item = Item(name='Recorded Apples', user_id=user['id'], checked=True,
                    purchased_at=datetime(2026, 12, 1, 18))
        db.session.add(item)
        db.session.commit()
        item_id = item.id
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row.get_by_role('img', name='Purchase recorded')).to_be_visible()
    page.wait_for_function('navigator.serviceWorker?.controller !== null', timeout=5000)
    page.context.set_offline(True)
    row.get_by_role('button', name='Mark pending').click()
    row.get_by_role('button', name='Mark done').click()
    expect(row.get_by_test_id('purchased-item-indicator')).to_have_count(0)
    expect(page.get_by_test_id('confirm-purchases')).to_be_disabled()
    wait_for_async(
        page,
        'async () => (await document.body._x_dataStack[0].readOfflineChecks()).some(entry => entry.checked && entry.reset_purchase)',
    )
    page.reload(wait_until='domcontentloaded')
    expect(row.get_by_role('button', name='Mark pending')).to_be_visible()
    expect(row.get_by_test_id('purchased-item-indicator')).to_have_count(0)
    page.context.set_offline(False)
    expect(page.get_by_test_id('confirm-purchases')).to_be_enabled(timeout=15000)
    with app.app_context():
        item = db.session.get(Item, item_id)
        assert item.checked is True
        assert item.purchased_at is None


@pytest.mark.parametrize('conflict', ['none', 'overwrite', 'keep'])
def test_offline_photo_edit_survives_reload_and_syncs(
    browser_page, live_server, create_user, app, conflict,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    user = create_user('offline-photo@example.com')
    with app.app_context():
        item = Item(name='Offline photo', user_id=user['id'])
        db.session.add(item)
        db.session.commit()
        item_id = item.id
    client = app.test_client()
    client.post('/login', data={'email': user['email'], 'password': user['password']})
    original = client.post(f'/api/items/{item_id}/photo',
                           data={'photo': (io.BytesIO(PHOTO), 'original.png')},
                           content_type='multipart/form-data')
    assert original.status_code == 200
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row.locator('img')).to_be_visible()
    wait_for_async(
        page,
        "async url => !!(await (await caches.open('shopping-list-photos-v1')).match(`${url}?size=thumb`))",
        original.get_json()['photo_url'],
    )
    page.context.set_offline(True)
    page.reload(wait_until='domcontentloaded')
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row.locator('img')).to_be_visible()
    assert row.locator('img').evaluate('(img) => img.complete && img.naturalWidth > 0')
    row.get_by_role('button', name='Update item photo').click()
    with page.expect_file_chooser() as chooser:
        page.get_by_test_id('photo-preview-replace').click()
    chooser.value.set_files({'name': 'offline.png', 'mimeType': 'image/png', 'buffer': PHOTO})
    expect(page.locator('div[role="status"]')).to_contain_text('photo change')
    page.reload(wait_until='domcontentloaded')
    expect(page.locator('div[role="status"]')).to_contain_text('photo change')
    expect(page.get_by_test_id(f'item-row-{item_id}').locator('img')).to_be_visible()
    if conflict != 'none':
        changed = client.post(f'/api/items/{item_id}/photo',
                              data={'photo': (io.BytesIO(PHOTO), 'remote.png')},
                              content_type='multipart/form-data')
        assert changed.status_code == 200
    page.context.set_offline(False)
    if conflict != 'none':
        expect(page.get_by_role('alert')).to_contain_text('photo changed on another device')
        if conflict == 'overwrite':
            page.once('dialog', lambda dialog: dialog.accept())
            page.get_by_role('button', name='Use my offline change').click()
        else:
            page.get_by_role('button', name='Keep server photo').click()
    page.wait_for_function('!Object.keys(document.body._x_dataStack[0].pendingPhotos).length', timeout=15000)
    with app.app_context():
        updated = db.session.get(Item, item_id)
        assert updated.photo_url != original.get_json()['photo_url']
        if conflict == 'overwrite':
            assert updated.photo_url != changed.get_json()['photo_url']
        elif conflict == 'keep':
            assert updated.photo_url == changed.get_json()['photo_url']
        new_url = updated.photo_url
    stored = client.get(new_url)
    assert stored.status_code == 200 and stored.content_type == 'image/jpeg'


def test_default_item_photos_show_offline_with_missing_photo_placeholder(
    browser_page, live_server, create_user, app,
):
    from PIL import Image
    from app.models import ItemPhoto

    expect = pytest.importorskip('playwright.sync_api').expect
    buffer = io.BytesIO()
    Image.new('RGB', (600, 400), 'green').save(buffer, format='JPEG')
    user = create_user('offline-default-photo@example.com')
    with app.app_context():
        photo = ItemPhoto(content=buffer.getvalue(), content_type='image/jpeg', thumbnail=buffer.getvalue())
        db.session.add(photo)
        db.session.flush()
        db.session.add_all([
            DefaultItemTemplate(name='Avocados', photo_url=f'/api/photos/{photo.id}'),
            DefaultItemTemplate(name='Lost Peppers', photo_url='/static/uploads/items/lost-peppers.jpg'),
        ])
        db.session.commit()
        thumb_url = f'/api/photos/{photo.id}?size=thumb'
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()
    page.wait_for_function('navigator.serviceWorker?.controller !== null', timeout=5000)
    wait_for_async(page, "async url => !!(await (await caches.open('shopping-list-photos-v1')).match(url))", thumb_url)
    wait_for_async(
        page, "async () => (await document.body._x_dataStack[0].readOfflineSnapshot('default-items'))?.length === 2"
    )
    page.context.set_offline(True)
    page.reload(wait_until='domcontentloaded')
    page.get_by_label('Open settings').click()
    page.get_by_test_id('settings-view-default-items').click()
    photo_img = page.locator('[data-testid="default-item-photo"][alt="Avocados"]')
    expect(photo_img).to_have_attribute('src', thumb_url)
    expect(photo_img).to_be_visible()
    page.wait_for_function(
        "() => { const img = document.querySelector('[data-testid=default-item-photo][alt=Avocados]'); return img && img.complete && img.naturalWidth > 0; }"
    )
    expect(page.get_by_test_id('default-item-photo-missing')).to_be_visible()
    page.context.set_offline(False)


def test_offline_add_then_delete_photo(browser_page, live_server, create_user, app):
    expect = pytest.importorskip('playwright.sync_api').expect
    user = create_user('offline-add-photo@example.com')
    with app.app_context():
        item = Item(name='Photo to add', user_id=user['id'])
        db.session.add(item)
        db.session.commit()
        item_id = item.id
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row).to_be_visible()
    expect(page.locator('div[role="status"]')).to_be_hidden(timeout=15000)
    page.context.set_offline(True)
    with page.expect_file_chooser() as chooser:
        row.get_by_role('button', name='Add item photo').click()
    chooser.value.set_files({'name': 'offline.png', 'mimeType': 'image/png', 'buffer': PHOTO})
    expect(row.locator('img')).to_be_visible()
    page.reload(wait_until='domcontentloaded')
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row.locator('img')).to_be_visible()
    page.context.set_offline(False)
    page.wait_for_function('!Object.keys(document.body._x_dataStack[0].pendingPhotos).length', timeout=15000)
    with app.app_context():
        assert db.session.get(Item, item_id).photo_url
    page.context.set_offline(True)
    row.get_by_role('button', name='Update item photo').click()
    page.once('dialog', lambda dialog: dialog.accept())
    page.get_by_test_id('photo-preview-delete').click()
    expect(row.get_by_role('button', name='Add item photo')).to_be_visible()
    page.reload(wait_until='domcontentloaded')
    expect(page.get_by_test_id(f'item-row-{item_id}').get_by_role('button', name='Add item photo')).to_be_visible()
    page.context.set_offline(False)
    page.wait_for_function('!Object.keys(document.body._x_dataStack[0].pendingPhotos).length', timeout=15000)
    with app.app_context():
        assert db.session.get(Item, item_id).photo_url is None


def test_large_camera_photo_is_downscaled_in_browser_before_upload(browser_page, live_server, create_user, app):
    expect = pytest.importorskip('playwright.sync_api').expect
    from PIL import Image, ImageFilter

    # Camera JPEGs often exceed the 5 MB upload limit; the page must shrink them, which needs blob: images in the CSP.
    source = io.BytesIO()
    noise = Image.effect_noise((504, 378), 60).convert('RGB')
    noise.resize((8064, 6048), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2)).save(source, 'JPEG', quality=92)
    assert source.tell() > 5 * 1024 * 1024
    user = create_user('large-camera-photo@example.com')
    with app.app_context():
        item = Item(name='Crackers saltine', user_id=user['id'])
        db.session.add(item)
        db.session.commit()
        item_id = item.id
    page = browser_page
    dialogs = []
    page.on('dialog', lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row).to_be_visible()
    with page.expect_response(lambda response: response.url.endswith(f'/api/items/{item_id}/photo')) as upload:
        with page.expect_file_chooser() as chooser:
            row.get_by_role('button', name='Add item photo').click()
        chooser.value.set_files({'name': 'IMG_0001.jpg', 'mimeType': 'image/jpeg', 'buffer': source.getvalue()})
    assert upload.value.status == 200
    assert dialogs == []
    expect(row.locator('img')).to_be_visible()


def test_authenticated_app_exposes_offline_shell_and_manifest(auth_client):
    page = auth_client.get('/')
    assert page.status_code == 200
    assert b'rel="manifest"' in page.data
    assert b'indexedDB' in page.data

    with auth_client.get('/service-worker.js') as worker:
        assert worker.status_code == 200
        assert worker.headers['Service-Worker-Allowed'] == '/'
        assert 'connect-src' in worker.headers['Content-Security-Policy']
        assert b'__offline_shopping_list_shell__' in worker.data

    with auth_client.get('/static/manifest.webmanifest') as manifest:
        assert manifest.status_code == 200
        assert json.loads(manifest.data) == {
            'name': 'Grocery List',
            'short_name': 'Groceries',
            'start_url': '/',
            'scope': '/',
            'display': 'standalone',
            'background_color': '#f3f7f2',
            'theme_color': '#16a34a',
        }


def test_checked_state_survives_offline_reload_and_syncs(
    browser_page, live_server, create_user, app,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    user = create_user('offline-browser@example.com')
    with app.app_context():
        db.session.add(DefaultItemTemplate(name='Apples'))
        item = Item(name='Apples', quantity=1, user_id=user['id'])
        db.session.add(item)
        db.session.commit()
        item_id = item.id

    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()

    row = page.get_by_test_id(f'item-row-{item_id}')
    checkbox = row.get_by_role('button', name='Mark done')
    expect(checkbox).to_be_visible()
    assert page.evaluate("window.isSecureContext && 'serviceWorker' in navigator")
    page.wait_for_function('navigator.serviceWorker?.controller !== null', timeout=5000)
    assert page.evaluate("document.body._x_dataStack[0].offlineStorageAvailable"), page.evaluate(
        "({error: document.body._x_dataStack[0].offlineStorageError, indexedDB: !!window.indexedDB})"
    )

    page.context.set_offline(True)
    checkbox.click()
    page.wait_for_function(
        'document.body._x_dataStack[0].offlineStorageError || document.body._x_dataStack[0].pendingOfflineCheckCount > 0'
    )
    assert not page.evaluate("document.body._x_dataStack[0].offlineStorageError"), page.get_by_role('status').inner_text()
    expect(row.get_by_role('button', name='Mark pending')).to_be_visible()
    expect(page.get_by_role('status')).to_contain_text('1 change saved on this device')
    expect(page.get_by_test_id('confirm-purchases')).to_be_disabled()
    expect(page.get_by_test_id('purchase-message')).to_have_count(0)

    page.reload(wait_until='domcontentloaded')
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row.get_by_role('button', name='Mark pending')).to_be_visible()
    expect(row.get_by_role('img', name='On default list')).to_be_visible()
    expect(page.get_by_test_id('confirm-purchases')).to_be_disabled()
    expect(row.get_by_test_id('purchased-item-indicator')).to_have_count(0)

    with app.app_context():
        concurrent_item = db.session.get(Item, item_id)
        concurrent_item.name = 'Fresh Apples'
        concurrent_item.version = 2
        db.session.commit()

    with page.expect_response(
        lambda response: f'/api/items/{item_id}' in response.url and
        response.request.method == 'PATCH' and response.status == 200,
        timeout=10000,
    ) as sync_response:
        page.context.set_offline(False)
    assert sync_response.value.status == 200

    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        with app.app_context():
            item = db.session.get(Item, item_id)
            if item and item.checked:
                break
        time.sleep(0.05)
    with app.app_context():
        item = db.session.get(Item, item_id)
        assert item.checked is True
        assert item.name == 'Fresh Apples'

    page.once('dialog', lambda dialog: dialog.dismiss())
    page.locator('form[action="/logout"] button').click()
    expect(page).to_have_url(f'{live_server}/')
    assert page.evaluate(
        "caches.keys().then(names => names.includes('shopping-list-shell-v1'))"
    )
    page.once('dialog', lambda dialog: dialog.accept())
    page.locator('form[action="/logout"] button').click()
    expect(page).to_have_url(f'{live_server}/login')
    assert page.evaluate(
        "caches.keys().then(names => names.every(name => name !== 'shopping-list-shell-v1'))"
    )
