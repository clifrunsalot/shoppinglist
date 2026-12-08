import json
import time

import pytest

from app.db import db
from app.models import Item


def test_authenticated_app_exposes_offline_shell_and_manifest(auth_client):
    page = auth_client.get('/')
    assert page.status_code == 200
    assert b'rel="manifest"' in page.data
    assert b'indexedDB' in page.data

    worker = auth_client.get('/service-worker.js')
    assert worker.status_code == 200
    assert worker.headers['Service-Worker-Allowed'] == '/'
    assert 'connect-src' in worker.headers['Content-Security-Policy']
    assert b'__offline_shopping_list_shell__' in worker.data

    manifest = auth_client.get('/static/manifest.webmanifest')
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

    page.reload(wait_until='domcontentloaded')
    row = page.get_by_test_id(f'item-row-{item_id}')
    expect(row.get_by_role('button', name='Mark pending')).to_be_visible()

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

    page.locator('form[action="/logout"] button').click()
    expect(page).to_have_url(f'{live_server}/login')
    assert page.evaluate(
        "caches.keys().then(names => names.every(name => name !== 'shopping-list-shell-v1'))"
    )
