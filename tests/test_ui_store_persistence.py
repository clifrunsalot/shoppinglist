import pytest

from app.db import db
from app.models import DefaultCategoryTemplate, DefaultItemTemplate, DefaultStoreTemplate, Item, Store


def open_detail_panel(page):
    detail_panel = page.get_by_test_id('item-detail-panel')
    if detail_panel.count() == 0:
        page.get_by_test_id('open-detail-panel').click()
    detail_panel.wait_for()
    page.get_by_test_id('detail-tab-advanced').wait_for()


def open_settings(page):
    page.get_by_label('Open settings').click()
    page.get_by_role('heading', name='Settings').wait_for()


@pytest.mark.parametrize('width', [390, 1280])
def test_user_guide_search_filters_topics_and_restores_expansion(
    browser_page, live_server, create_user, width,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    user = create_user('guide-search@example.com')
    page = browser_page
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()
    page.goto(f'{live_server}/help?ref=settings', wait_until='domcontentloaded')
    search = page.get_by_role('searchbox', name='Search guide topics')
    expect(search).to_be_visible()
    add_topic = page.locator('details').filter(has_text='How do I add an item?')
    add_topic.locator('summary').click()
    search.fill('  CONFIRM   PURCHASES  ')
    expect(page.get_by_role('heading', name='Purchase History', exact=True)).to_be_visible()
    expect(page.get_by_role('heading', name='Managing Your List', exact=True)).to_be_hidden()
    expect(page.get_by_role('status')).to_have_text('1 topic shown.')
    search.fill('TEMPORARY password')
    forgot_topic = page.locator('details').filter(has_text='I forgot my password')
    expect(forgot_topic).to_be_visible()
    expect(forgot_topic).to_have_attribute('open', '')
    expect(page.get_by_role('heading', name='Purchase History', exact=True)).to_be_hidden()
    page.get_by_role('button', name='Clear', exact=True).click()
    expect(search).to_have_value('')
    expect(add_topic).to_be_visible()
    expect(add_topic).to_have_attribute('open', '')
    expect(forgot_topic).not_to_have_attribute('open', '')
    expect(page.get_by_role('button', name='Clear', exact=True)).to_be_disabled()
    search.fill('no-such-guide-topic')
    expect(page.get_by_text('No topics found. Try another search.', exact=True)).to_be_visible()
    expect(page.get_by_role('status')).to_have_text('0 topics shown.')
    search.press('Escape')
    expect(search).to_have_value('')
    expect(page.get_by_role('heading', name='Managing Your List', exact=True)).to_be_visible()
    expect(page.get_by_text('No topics found. Try another search.', exact=True)).to_be_hidden()
    back = page.get_by_role('link', name='Back', exact=False)
    expect(back).to_have_attribute('href', '/?settings=1')
    back.click()
    expect(page.get_by_role('heading', name='Settings', exact=True)).to_be_visible()


@pytest.mark.parametrize('width', [320, 390, 768, 1280])
@pytest.mark.parametrize('admin', [False, True])
def test_header_compacts_mobile_and_preserves_desktop(
    browser_page, live_server, create_user, width, admin,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    user = create_user('header-layout-user-with-long-email@example.com', admin=admin)
    page = browser_page
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()
    header = page.get_by_role('banner')
    expect(header).to_be_visible()
    expect(header.get_by_text(user['email'], exact=True)).to_be_visible()
    expect(header.get_by_text('Signed in', exact=True)).to_have_count(0)
    logout = header.get_by_role('button', name='Log out', exact=True)
    expect(logout.locator('svg:visible')).to_have_count(1)
    expect(logout).to_have_attribute('title', 'Log out')
    controls = [
        header.get_by_test_id('confirm-purchases'),
        header.get_by_role('button', name='Log out', exact=True),
    ]
    if admin:
        controls.append(header.get_by_role('link', name='Admin', exact=True))
    for control in controls:
        expect(control).to_be_visible()
        bounds = control.bounding_box()
        assert 0 <= bounds['x'] and bounds['x'] + bounds['width'] <= width
    if width < 640:
        assert header.bounding_box()['height'] <= 80
        title_bounds = header.get_by_role('heading', name='Grocery List').bounding_box()
        email_bounds = header.get_by_text(user['email'], exact=True).bounding_box()
        assert title_bounds['y'] + title_bounds['height'] <= email_bounds['y']
        assert all(control.bounding_box()['height'] >= 44 for control in controls)
    else:
        layout = header.evaluate("""element => {
            const styles = getComputedStyle(element);
            return {display: styles.display, direction: styles.flexDirection,
                    paddingTop: styles.paddingTop, paddingBottom: styles.paddingBottom};
        }""")
        assert layout == {'display': 'flex', 'direction': 'row', 'paddingTop': '12px', 'paddingBottom': '12px'}
        assert header.get_by_test_id('confirm-purchases').evaluate(
            'element => getComputedStyle(element).fontSize'
        ) == '14px'
    assert header.evaluate('(element) => element.scrollWidth <= element.clientWidth')
    control_bounds = [control.bounding_box() for control in controls]
    for index, left in enumerate(control_bounds):
        for right in control_bounds[index + 1:]:
            assert (left['x'] + left['width'] <= right['x'] or
                    right['x'] + right['width'] <= left['x'] or
                    left['y'] + left['height'] <= right['y'] or
                    right['y'] + right['height'] <= left['y'])
    def cancel_logout(dialog):
        assert dialog.type == 'confirm'
        assert dialog.message == 'Log out of your account?'
        dialog.dismiss()

    page.once('dialog', cancel_logout)
    logout.click()
    expect(page).to_have_url(f'{live_server}/')
    expect(header).to_be_visible()
    page.once('dialog', lambda dialog: dialog.accept())
    logout.click()
    expect(page).to_have_url(f'{live_server}/login')


@pytest.mark.parametrize('width', [390, 1280])
def test_purchase_capture_per_store_and_recorded_icon(
    browser_page, live_server, seeded_store_persistence_data, app, width,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    data = seeded_store_persistence_data
    with app.app_context():
        apples = db.session.get(Item, data['item_ids']['apples'])
        bread = db.session.get(Item, data['item_ids']['bread'])
        apples.checked = True
        bread.checked = True
        bread.store_id = data['store_ids']['market']
        db.session.commit()
    page = browser_page
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(data['email'])
    page.locator('#password').fill(data['password'])
    page.get_by_role('button', name='Sign In').click()
    page.get_by_test_id('store-filter-trigger').click()
    page.get_by_test_id(f"store-filter-{data['store_ids']['pantry']}").click()
    capture = page.get_by_test_id('confirm-purchases')
    expect(capture).to_have_text('Confirm Purchases (1)')
    capture.click()
    review = page.get_by_test_id(f"purchase-review-{data['item_ids']['apples']}")
    expect(page.get_by_role('dialog')).to_be_visible()
    expect(review).to_contain_text('Apples')
    expect(review.get_by_role('button', name='Undo', exact=True)).to_be_visible()
    expect(page.get_by_role('dialog').locator('input, select')).to_have_count(0)
    with page.expect_response(lambda response: '/confirm-purchased' in response.url) as recorded:
        page.get_by_test_id('purchase-capture-submit').click()
    assert recorded.value.status == 200
    assert recorded.value.json()['captured'] == 1
    expect(page.get_by_test_id('purchase-message')).to_contain_text('1 purchase recorded')
    apples_row = page.get_by_test_id(f"item-row-{data['item_ids']['apples']}")
    expect(apples_row.get_by_role('img', name='Purchase recorded')).to_be_visible()
    expect(apples_row.get_by_role('button', name='Mark pending')).to_be_visible()
    expect(capture).to_be_disabled()
    page.get_by_test_id('store-filter-trigger').click()
    page.get_by_test_id(f"store-filter-{data['store_ids']['market']}").click()
    expect(capture).to_have_text('Confirm Purchases (1)')
    capture.click()
    expect(page.get_by_test_id(f"purchase-review-{data['item_ids']['apples']}")).to_have_count(0)
    page.get_by_test_id('purchase-capture-submit').click()
    bread_row = page.get_by_test_id(f"item-row-{data['item_ids']['bread']}")
    expect(bread_row.get_by_role('img', name='Purchase recorded')).to_be_visible()
    expect(capture).to_be_disabled()
    page.get_by_test_id('store-filter-clear').click()
    apples_row.get_by_role('button', name='Mark pending').click()
    expect(apples_row.get_by_test_id('purchased-item-indicator')).to_have_count(0)
    apples_row.get_by_role('button', name='Mark done').click()
    expect(capture).to_have_text('Confirm Purchases (1)')
    page.reload(wait_until='domcontentloaded')
    expect(apples_row.get_by_test_id('purchased-item-indicator')).to_have_count(0)
    expect(bread_row.get_by_role('img', name='Purchase recorded')).to_be_visible()


def test_purchase_capture_retry_survives_lost_response(
    browser_page, live_server, seeded_store_persistence_data, app,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    data = seeded_store_persistence_data
    with app.app_context():
        db.session.get(Item, data['item_ids']['apples']).checked = True
        db.session.commit()
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(data['email'])
    page.locator('#password').fill(data['password'])
    page.get_by_role('button', name='Sign In').click()
    page.get_by_test_id('confirm-purchases').click()
    requests = []

    def lose_response(route):
        requests.append(route.request.post_data_json)
        response = route.fetch()
        assert response.status == 200
        route.abort()

    page.route('**/api/items/confirm-purchased', lose_response)
    page.get_by_test_id('purchase-capture-submit').click()
    expect(page.get_by_test_id('purchase-message')).to_contain_text('Failed to fetch')
    page.unroute('**/api/items/confirm-purchased', lose_response)
    page.reload(wait_until='domcontentloaded')
    capture = page.get_by_test_id('confirm-purchases')
    expect(capture).to_have_text('Retry Purchase Confirmation')
    expect(capture).to_be_enabled()
    capture.click()
    expect(page.get_by_role('dialog').get_by_role('button', name='Undo', exact=True)).to_be_disabled()
    with page.expect_response(lambda response: '/confirm-purchased' in response.url) as retried:
        page.get_by_test_id('purchase-capture-submit').click()
    assert retried.value.status == 200
    assert retried.value.request.post_data_json == requests[0]
    expect(page.get_by_test_id('purchase-message')).to_contain_text('1 purchase recorded')
    expect(capture).to_be_disabled()


@pytest.mark.parametrize('width', [390, 1280])
def test_purchase_dialog_undo_unchecks_and_excludes_item(
    browser_page, live_server, seeded_store_persistence_data, app, width,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    data = seeded_store_persistence_data
    with app.app_context():
        for item_id in data['item_ids'].values():
            db.session.get(Item, item_id).checked = True
        db.session.commit()
    page = browser_page
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(data['email'])
    page.locator('#password').fill(data['password'])
    page.get_by_role('button', name='Sign In').click()
    page.get_by_test_id('confirm-purchases').click()
    apples_review = page.get_by_test_id(f"purchase-review-{data['item_ids']['apples']}")
    apples_review.get_by_role('button', name='Undo', exact=True).click()
    expect(apples_review).to_have_count(0)
    with app.app_context():
        apples = db.session.get(Item, data['item_ids']['apples'])
        assert apples.checked is False
        assert apples.purchased_at is None
    with page.expect_response(lambda response: '/confirm-purchased' in response.url) as captured:
        page.get_by_test_id('purchase-capture-submit').click()
    assert captured.value.json()['captured'] == 1
    assert [item['id'] for item in captured.value.json()['items']] == [data['item_ids']['bread']]
    expect(page.get_by_test_id('purchase-message')).to_contain_text('1 purchase recorded')
    apples_row = page.get_by_test_id(f"item-row-{data['item_ids']['apples']}")
    apples_row.get_by_role('button', name='Mark done').click()
    page.get_by_test_id('confirm-purchases').click()
    page.get_by_role('dialog').get_by_role('button', name='Undo', exact=True).click()
    expect(page.get_by_role('dialog').get_by_role('button', name='Undo', exact=True)).to_have_count(0)
    expect(page.get_by_test_id('purchase-capture-submit')).to_be_disabled()
    page.get_by_role('dialog').get_by_role('button', name='Close', exact=True).click()
    page.reload(wait_until='domcontentloaded')
    expect(apples_row.get_by_role('button', name='Mark done')).to_be_visible()
    expect(page.get_by_test_id('confirm-purchases')).to_be_disabled()


def test_most_purchased_settings_import_preserves_existing_items(
    browser_page, live_server, seeded_store_persistence_data, app, monkeypatch,
):
    from datetime import datetime
    import app.main as main

    expect = pytest.importorskip('playwright.sync_api').expect
    page = browser_page
    data = seeded_store_persistence_data
    with app.app_context():
        for item_id in data['item_ids'].values():
            db.session.get(Item, item_id).checked = True
        db.session.commit()
    monkeypatch.setattr(main, '_purchase_now', lambda: datetime(2026, 12, 1, 18))
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(data['email'])
    page.locator('#password').fill(data['password'])
    page.get_by_role('button', name='Sign In').click()
    for day in [1, 2]:
        monkeypatch.setattr(main, '_purchase_now', lambda: datetime(2026, 12, day, 18))
        if day == 2:
            for item_id in data['item_ids'].values():
                row = page.get_by_test_id(f'item-row-{item_id}')
                row.get_by_role('button', name='Mark pending').click()
                row.get_by_role('button', name='Mark done').click()
        page.get_by_test_id('confirm-purchases').click()
        page.get_by_test_id('purchase-capture-submit').click()
        expect(page.get_by_test_id('purchase-message')).to_contain_text('2 purchases recorded')
        expect(page.get_by_test_id('confirm-purchases')).to_be_disabled()
    with app.app_context():
        db.session.delete(db.session.get(Item, data['item_ids']['apples']))
        db.session.get(Item, data['item_ids']['bread']).quantity = 9
        db.session.commit()
    page.reload(wait_until='domcontentloaded')
    open_settings(page)
    page.get_by_test_id('settings-import-most-purchased').click()
    expect(page.get_by_test_id('settings-import-most-purchased-message')).to_have_text(
        '1 imported; 1 already on your list.'
    )
    page.get_by_test_id('settings-import-most-purchased').click()
    expect(page.get_by_test_id('settings-import-most-purchased-message')).to_have_text(
        '0 imported; 2 already on your list.'
    )
    with app.app_context():
        assert Item.query.filter_by(name='Apples').count() == 1
        bread = db.session.get(Item, data['item_ids']['bread'])
        assert bread.quantity == 9
        assert bread.checked is True


@pytest.mark.parametrize('width', [390, 1280])
def test_default_indicator_in_normal_list(browser_page, live_server, seeded_store_persistence_data, app, width):
    expect = pytest.importorskip('playwright.sync_api').expect
    with app.app_context():
        db.session.add(DefaultItemTemplate(name='Apples'))
        db.session.commit()
    page = browser_page
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()
    apples = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    bread = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['bread']}")
    expect(apples.get_by_role('img', name='On default list')).to_be_visible()
    expect(bread.get_by_test_id('default-item-indicator')).to_have_count(0)
    apples.click()
    open_detail_panel(page)
    expect(page.get_by_test_id('add-to-defaults')).to_have_count(0)
    page.get_by_test_id('detail-tab-advanced').click()
    expect(page.get_by_test_id('add-to-defaults')).to_have_count(0)
    page.get_by_test_id('panel-close').click()
    bread.click()
    open_detail_panel(page)
    expect(page.get_by_test_id('add-to-defaults')).to_be_visible()


@pytest.mark.parametrize('width', [390, 1280])
def test_item_photo_picker_allows_library_selection_and_replacement(
    browser_page, live_server, seeded_store_persistence_data, app, tmp_path, monkeypatch, width,
):
    import base64

    expect = pytest.importorskip('playwright.sync_api').expect
    monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    monkeypatch.setitem(app.config, 'UPLOAD_FOLDER', str(tmp_path / 'uploads' / 'items'))
    page = browser_page
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()
    item_id = seeded_store_persistence_data['item_ids']['apples']
    row = page.get_by_test_id(f'item-row-{item_id}')
    picker = row.locator('input[type="file"]')
    assert picker.get_attribute('capture') is None
    expect(picker).to_have_attribute('accept', 'image/jpeg,image/png,image/webp')
    image = base64.b64decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aE1sAAAAASUVORK5CYII='
    )
    with page.expect_file_chooser() as chooser:
        row.get_by_role('button', name='Add item photo', exact=True).click()
    with page.expect_response(lambda response: '/photo' in response.url and response.request.method == 'POST') as uploaded:
        chooser.value.set_files({'name': 'album.png', 'mimeType': 'image/png', 'buffer': image})
    assert uploaded.value.status == 200
    first_url = uploaded.value.json()['photo_url']
    expect(row.locator('img')).to_have_attribute('src', f"data:image/png;base64,{base64.b64encode(image).decode()}")
    row.get_by_role('button', name='Update item photo', exact=True).click()
    with page.expect_file_chooser() as chooser:
        page.get_by_test_id('photo-preview-replace').click()
    with page.expect_response(lambda response: '/photo' in response.url and response.request.method == 'POST') as replaced:
        chooser.value.set_files({'name': 'another-album-photo.png', 'mimeType': 'image/png', 'buffer': image})
    assert replaced.value.status == 200
    assert replaced.value.json()['photo_url'] != first_url
    expect(row.locator('img')).to_be_visible()
    assert row.locator('img').evaluate('(img) => img.complete && img.naturalWidth > 0')


@pytest.mark.parametrize('width', [390, 1280])
def test_default_catalog_refreshes_after_contribution(
    browser_page, live_server, seeded_store_persistence_data, app, width,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    with app.app_context():
        db.session.add(DefaultItemTemplate(name='Existing Default'))
        db.session.commit()
    page = browser_page
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()
    page.get_by_test_id('open-add-panel').click()
    page.get_by_test_id('add-tab-defaults').click()
    expect(page.get_by_role('button', name='Existing Default', exact=False)).to_be_visible()
    page.get_by_test_id('panel-close').click()
    page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}").click()
    open_detail_panel(page)
    page.get_by_test_id('detail-name-input').fill('ice block')
    page.get_by_test_id('add-to-defaults').click()
    expect(page.get_by_test_id('default-contribution-message')).to_have_text(
        '"ice block" was added to the default list.'
    )
    page.get_by_test_id('panel-close').click()
    page.get_by_test_id('open-add-panel').click()
    page.get_by_test_id('add-tab-defaults').click()
    expect(page.get_by_role('button', name='ice block', exact=False)).to_be_visible()
    page.get_by_test_id('panel-close').click()
    open_settings(page)
    page.get_by_test_id('settings-view-default-items').click()
    expect(page.get_by_role('button', name='ice block', exact=False)).to_be_visible()
    page.get_by_test_id('panel-close').click()
    with app.app_context():
        db.session.add(DefaultItemTemplate(name='ice brick'))
        db.session.commit()
    open_settings(page)
    page.get_by_test_id('settings-view-default-items').click()
    expect(page.get_by_role('button', name='ice brick', exact=False)).to_be_visible()


@pytest.mark.parametrize('width', [390, 1280])
def test_selected_item_contribution_saves_edits_and_hides_action(
    browser_page, live_server, seeded_store_persistence_data, app, width,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    page = browser_page
    photo_url = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'
    with app.app_context():
        source = db.session.get(Item, seeded_store_persistence_data['item_ids']['apples'])
        source.photo_url = photo_url
        db.session.commit()
    page.set_viewport_size({'width': width, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()
    page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}").click()
    open_detail_panel(page)
    page.get_by_test_id('detail-name-input').fill('Fresh Basil')
    page.get_by_test_id('add-to-defaults').click()
    message = page.get_by_test_id('default-contribution-message')
    expect(message).to_have_text('"Fresh Basil" was added to the default list.')
    expect(page.get_by_test_id(
        f"item-row-{seeded_store_persistence_data['item_ids']['apples']}"
    ).get_by_test_id('default-item-indicator')).to_be_visible()
    expect(page.get_by_test_id('add-to-defaults')).to_have_count(0)
    with app.app_context():
        assert DefaultItemTemplate.query.filter_by(name='Fresh Basil').count() == 1
    page.get_by_test_id('panel-close').click()
    open_settings(page)
    page.get_by_test_id('settings-view-default-items').click()
    expect(page.get_by_test_id('default-item-photo')).to_have_attribute('src', photo_url)
    expect(page.get_by_test_id('default-item-photo')).to_be_visible()
    assert page.get_by_test_id('default-item-photo').evaluate('(img) => img.complete && img.naturalWidth > 0')


@pytest.mark.parametrize('add_anyway', [False, True])
@pytest.mark.parametrize('default_name,item_name', [('Broccoli', 'Brocolli'), ('ice block', 'ice brick')])
def test_selected_item_contribution_spelling_choices(
    browser_page, live_server, seeded_store_persistence_data, app, add_anyway, default_name, item_name,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    with app.app_context():
        db.session.add(DefaultItemTemplate(name=default_name))
        db.session.commit()
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()
    page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}").click()
    open_detail_panel(page)
    page.get_by_test_id('detail-name-input').fill(item_name)
    page.get_by_test_id('add-to-defaults').click()
    expect(page.get_by_test_id('default-contribution-matches')).to_be_visible()
    if add_anyway:
        page.get_by_test_id('default-contribution-add-anyway').click()
        expect(page.get_by_test_id('default-contribution-message')).to_have_text(
            f'"{item_name}" was added to the default list.'
        )
    else:
        page.get_by_role('button', name=f'Use existing default: {default_name}', exact=True).click()
        expect(page.get_by_test_id('default-contribution-message')).to_contain_text(
            f'Now using the default name "{default_name}".'
        )
    expect(page.get_by_test_id('add-to-defaults')).to_have_count(0)
    with app.app_context():
        assert DefaultItemTemplate.query.filter_by(name=item_name).count() == int(add_anyway)


@pytest.mark.parametrize('accept', [False, True])
def test_use_default_confirms_duplicate_removal(
    browser_page, live_server, seeded_store_persistence_data, app, accept,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    source_id = seeded_store_persistence_data['item_ids']['apples']
    with app.app_context():
        template = DefaultItemTemplate(name='ice block')
        db.session.add(template)
        db.session.flush()
        source = db.session.get(Item, source_id)
        source.name = 'ice brick'
        target = Item(name='ice block', user_id=source.user_id, quantity=7,
                      unit='bag', template_item_id=template.id)
        db.session.add(target)
        db.session.commit()
        target_id = target.id
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()
    page.get_by_test_id(f'item-row-{source_id}').click()
    open_detail_panel(page)
    page.get_by_test_id('add-to-defaults').click()
    page.once('dialog', lambda dialog: dialog.accept() if accept else dialog.dismiss())
    page.get_by_role('button', name='Use existing default: ice block', exact=True).click()
    if accept:
        expect(page.get_by_test_id('default-contribution-message')).to_contain_text('removed the duplicate')
    else:
        expect(page.get_by_test_id('default-contribution-matches')).to_be_visible()
        expect(page.get_by_test_id('add-to-defaults')).to_be_enabled()
    with app.app_context():
        assert (db.session.get(Item, source_id) is None) is accept
        assert db.session.get(Item, target_id).quantity == 7


def test_selected_item_contribution_surfaces_request_failure(
    browser_page, live_server, seeded_store_persistence_data,
):
    expect = pytest.importorskip('playwright.sync_api').expect
    page = browser_page
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()
    item_id = seeded_store_persistence_data['item_ids']['apples']
    page.get_by_test_id(f'item-row-{item_id}').click()
    open_detail_panel(page)
    page.route(
        f'**/api/items/{item_id}/add-to-defaults',
        lambda route: route.fulfill(status=409, json={'error': 'Item changed. Reload it before adding to defaults.'}),
    )
    page.get_by_test_id('add-to-defaults').click()
    expect(page.get_by_test_id('default-contribution-message')).to_have_text(
        'Item changed. Reload it before adding to defaults.'
    )
    expect(page.get_by_test_id('add-to-defaults')).to_be_enabled()


@pytest.fixture
def seeded_store_persistence_data(app, create_user):
    user = create_user('browser-user@example.com')

    with app.app_context():
        produce_category = DefaultCategoryTemplate(name='Produce')
        bakery_category = DefaultCategoryTemplate(name='Bakery')
        db.session.add_all([produce_category, bakery_category])
        pantry_template = DefaultStoreTemplate(name='Pantry', sort_order=0)
        market_template = DefaultStoreTemplate(name='Market', sort_order=0)
        db.session.add_all([pantry_template, market_template])
        db.session.flush()

        pantry = Store(name='Pantry', user_id=user['id'], sort_order=10, template_store_id=pantry_template.id)
        market = Store(name='Market', user_id=user['id'], sort_order=20, template_store_id=market_template.id)
        db.session.add_all([pantry, market])
        db.session.flush()

        apples = Item(name='Apples', quantity=1, user_id=user['id'], sort_order=10, store_id=pantry.id)
        bread = Item(name='Bread', quantity=1, user_id=user['id'], sort_order=20, store_id=pantry.id)
        extra_items = [
            Item(name=f'Item {index}', quantity=1, user_id=user['id'], sort_order=30 + index, store_id=pantry.id)
            for index in range(1, 19)
        ]
        db.session.add_all([apples, bread, *extra_items])
        db.session.commit()

        return {
            'email': user['email'],
            'password': user['password'],
            'category_names': {'produce': produce_category.name, 'bakery': bakery_category.name},
            'item_ids': {'apples': apples.id, 'bread': bread.id},
            'store_ids': {'pantry': pantry.id, 'market': market.id},
        }


@pytest.fixture
def seeded_settings_import_default_items_data(app, create_user):
    user = create_user('settings-import-user@example.com')

    with app.app_context():
        produce_category = DefaultCategoryTemplate(name='Produce')
        db.session.add(produce_category)
        pantry_template = DefaultStoreTemplate(name='Pantry', sort_order=0)
        db.session.add(pantry_template)
        db.session.flush()

        existing_item = Item(name='Apples', quantity=9, unit='crate', category='Snacks', user_id=user['id'], sort_order=90, checked=True)
        db.session.add(existing_item)
        db.session.flush()

        default_template = DefaultItemTemplate(
            name='Apples',
            quantity=3,
            unit='bag',
            category='Produce',
            sort_order=15,
            store_template_id=pantry_template.id,
        )
        db.session.add(default_template)
        db.session.commit()

        return {
            'email': user['email'],
            'password': user['password'],
            'item_id': existing_item.id,
            'category_name': produce_category.name,
        }


@pytest.fixture
def seeded_category_filter_row_data(app, create_user):
    user = create_user('category-filter-user@example.com')

    with app.app_context():
        produce_category = DefaultCategoryTemplate(name='Produce')
        bakery_category = DefaultCategoryTemplate(name='Bakery')
        frozen_category = DefaultCategoryTemplate(name='Frozen')
        db.session.add_all([produce_category, bakery_category, frozen_category])
        db.session.flush()

        apples = Item(name='Apples', quantity=1, user_id=user['id'], sort_order=10, category='Produce')
        bread = Item(name='Bread', quantity=1, user_id=user['id'], sort_order=20, category='Bakery')
        soap = Item(name='Soap', quantity=1, user_id=user['id'], sort_order=30)
        db.session.add_all([apples, bread, soap])
        db.session.commit()

        return {
            'email': user['email'],
            'password': user['password'],
            'category_ids': {
                'produce': produce_category.id,
                'bakery': bakery_category.id,
                'frozen': frozen_category.id,
            },
            'item_ids': {
                'apples': apples.id,
                'bread': bread.id,
                'soap': soap.id,
            },
        }


@pytest.fixture
def seeded_alphabetical_item_order_data(app, create_user):
    user = create_user('alphabetical-order-user@example.com')

    with app.app_context():
        db.session.add_all(
            [
                Item(name='Zulu Apples', quantity=1, user_id=user['id'], sort_order=10),
                Item(name='bananas', quantity=1, user_id=user['id'], sort_order=1),
                Item(name='Carrots', quantity=1, user_id=user['id'], sort_order=5),
            ]
        )
        db.session.commit()

    return {
        'email': user['email'],
        'password': user['password'],
    }


@pytest.fixture
def seeded_store_filter_ui_data(app, create_user):
    user = create_user('store-filter-ui-user@example.com')

    with app.app_context():
        pantry_template = DefaultStoreTemplate(name='Pantry', sort_order=0)
        market_template = DefaultStoreTemplate(name='Market', sort_order=0)
        db.session.add_all([pantry_template, market_template])
        db.session.flush()

        pantry = Store(name='Pantry', user_id=user['id'], sort_order=10, template_store_id=pantry_template.id)
        market = Store(name='Market', user_id=user['id'], sort_order=20, template_store_id=market_template.id)
        db.session.add_all([pantry, market])
        db.session.flush()

        apples = Item(name='Apples', quantity=1, user_id=user['id'], sort_order=10, store_id=pantry.id)
        bread = Item(name='Bread', quantity=1, user_id=user['id'], sort_order=20, store_id=market.id)
        db.session.add_all([apples, bread])
        db.session.commit()

        return {
            'email': user['email'],
            'password': user['password'],
            'store_ids': {'pantry': pantry.id, 'market': market.id},
            'item_ids': {'apples': apples.id, 'bread': bread.id},
            'store_names': {'pantry': pantry.name, 'market': market.name},
        }


def test_store_selection_persists_when_switching_items(browser_page, live_server, seeded_store_persistence_data, app):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    bread_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['bread']}")
    apples_row.wait_for()
    bread_row.wait_for()

    apples_row.click()
    open_detail_panel(page)
    page.get_by_test_id('detail-tab-advanced').click()

    store_select = page.get_by_test_id('detail-store-select')
    store_select.select_option(str(seeded_store_persistence_data['store_ids']['market']))
    page.get_by_test_id('panel-close').click()
    bread_row.click()
    apples_row.click()
    open_detail_panel(page)
    page.get_by_test_id('detail-tab-advanced').click()

    expect(store_select).to_have_value(str(seeded_store_persistence_data['store_ids']['market']))

    page.reload(wait_until='domcontentloaded')
    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)
    page.get_by_test_id('detail-tab-advanced').click()
    expect(page.get_by_test_id('detail-store-select')).to_have_value(str(seeded_store_persistence_data['store_ids']['market']))

    with app.app_context():
        apples = db.session.get(Item, seeded_store_persistence_data['item_ids']['apples'])
        assert apples.store_id == seeded_store_persistence_data['store_ids']['market']


def test_category_selection_persists_when_switching_items(browser_page, live_server, seeded_store_persistence_data, app):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    bread_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['bread']}")
    apples_row.wait_for()
    bread_row.wait_for()

    apples_row.click()
    open_detail_panel(page)
    page.get_by_test_id('detail-tab-advanced').click()

    category_select = page.get_by_test_id('detail-category-select')
    category_select.select_option(seeded_store_persistence_data['category_names']['bakery'])
    page.get_by_test_id('panel-close').click()
    bread_row.click()
    apples_row.click()
    open_detail_panel(page)
    page.get_by_test_id('detail-tab-advanced').click()

    expect(category_select).to_have_value(seeded_store_persistence_data['category_names']['bakery'])

    page.reload(wait_until='domcontentloaded')
    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)
    page.get_by_test_id('detail-tab-advanced').click()
    expect(page.get_by_test_id('detail-category-select')).to_have_value(seeded_store_persistence_data['category_names']['bakery'])

    with app.app_context():
        apples = db.session.get(Item, seeded_store_persistence_data['item_ids']['apples'])
        assert apples.category == seeded_store_persistence_data['category_names']['bakery']


def test_category_filter_row_uses_default_categories_with_items(browser_page, live_server, seeded_category_filter_row_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_category_filter_row_data['email'])
    page.locator('#password').fill(seeded_category_filter_row_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_category_filter_row_data['item_ids']['apples']}")
    bread_row = page.get_by_test_id(f"item-row-{seeded_category_filter_row_data['item_ids']['bread']}")
    soap_row = page.get_by_test_id(f"item-row-{seeded_category_filter_row_data['item_ids']['soap']}")
    apples_row.wait_for()

    expect(page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['produce']}" )).to_be_visible()
    expect(page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['bakery']}" )).to_be_visible()
    expect(page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['frozen']}" )).to_have_count(0)

    page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['produce']}").click()

    expect(apples_row).to_be_visible()
    expect(bread_row).to_be_hidden()
    expect(soap_row).to_be_hidden()


def test_category_filter_row_stays_on_one_line_on_mobile(browser_page, live_server, seeded_category_filter_row_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_category_filter_row_data['email'])
    page.locator('#password').fill(seeded_category_filter_row_data['password'])
    page.get_by_role('button', name='Sign In').click()

    rail = page.get_by_test_id('category-filter-rail')
    expect(rail).to_be_visible()
    expect(page.get_by_test_id('category-filter-all')).to_be_visible()
    expect(page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['produce']}" )).to_be_visible()
    expect(page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['bakery']}" )).to_be_visible()
    expect(page.get_by_test_id('category-filter-pending')).to_be_visible()
    expect(page.get_by_test_id('category-filter-done')).to_be_visible()

    top_positions = page.locator('[data-testid^="category-filter-"]').evaluate_all(
        "nodes => nodes.map(node => Math.round(node.getBoundingClientRect().top))"
    )

    assert len(set(top_positions)) == 1


def test_store_filter_shows_active_row_without_trigger_label_duplication(browser_page, live_server, seeded_store_filter_ui_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_filter_ui_data['email'])
    page.locator('#password').fill(seeded_store_filter_ui_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_filter_ui_data['item_ids']['apples']}")
    bread_row = page.get_by_test_id(f"item-row-{seeded_store_filter_ui_data['item_ids']['bread']}")
    apples_row.wait_for()
    bread_row.wait_for()

    store_trigger = page.get_by_test_id('store-filter-trigger')
    expect(store_trigger).to_be_visible()

    store_trigger.click()
    page.get_by_test_id(f"store-filter-{seeded_store_filter_ui_data['store_ids']['pantry']}").click()

    expect(page.get_by_test_id('store-filter-clear')).to_be_visible()
    expect(page.get_by_test_id('store-filter-active-name')).to_have_text(seeded_store_filter_ui_data['store_names']['pantry'])
    expect(store_trigger).not_to_contain_text(seeded_store_filter_ui_data['store_names']['pantry'])

    expect(apples_row).to_be_visible()
    expect(bread_row).to_be_hidden()

    page.get_by_test_id('store-filter-clear').click()
    expect(apples_row).to_be_visible()
    expect(bread_row).to_be_visible()


def test_store_filter_scrolls_on_short_viewport(browser_page, live_server, app, create_user):
    expect = pytest.importorskip('playwright.sync_api').expect
    user = create_user('store-filter-scroll@example.com')
    with app.app_context():
        db.session.add_all(
            DefaultStoreTemplate(name=f'Store {index:02d}', sort_order=100 + index)
            for index in range(20)
        )
        db.session.commit()

    page = browser_page
    page.set_viewport_size({'width': 390, 'height': 360})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(user['email'])
    page.locator('#password').fill(user['password'])
    page.get_by_role('button', name='Sign In').click()

    trigger = page.get_by_test_id('store-filter-trigger')
    trigger.click()
    all_stores = page.get_by_test_id('store-filter-all')
    last_store = page.get_by_role('button', name='Store 19', exact=True)
    expect(last_store).to_be_attached()
    expect(all_stores).to_be_in_viewport(ratio=1)
    expect(last_store).not_to_be_in_viewport()

    all_stores.hover()
    page.mouse.wheel(0, 1000)
    expect(last_store).to_be_in_viewport(ratio=1)
    page.mouse.wheel(0, -1000)
    expect(all_stores).to_be_in_viewport(ratio=1)

    page.mouse.wheel(0, 1000)
    expect(last_store).to_be_in_viewport(ratio=1)
    last_store.click()
    expect(trigger).to_have_attribute('aria-expanded', 'false')
    expect(page.get_by_test_id('store-filter-active-name')).to_have_text('Store 19')


def test_normal_mode_items_list_is_alphabetical_by_default(browser_page, live_server, seeded_alphabetical_item_order_data):
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_alphabetical_item_order_data['email'])
    page.locator('#password').fill(seeded_alphabetical_item_order_data['password'])
    page.get_by_role('button', name='Sign In').click()

    page.locator('[data-testid^="item-row-"]').first.wait_for()
    visible_rows = page.locator('[data-testid^="item-row-"]')
    visible_names = visible_rows.evaluate_all("nodes => nodes.slice(0, 3).map(node => node.querySelector('p.font-medium')?.textContent?.trim() || '')")

    assert visible_names == ['bananas', 'Carrots', 'Zulu Apples']


def test_active_filter_persists_after_refresh(browser_page, live_server, seeded_alphabetical_item_order_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_alphabetical_item_order_data['email'])
    page.locator('#password').fill(seeded_alphabetical_item_order_data['password'])
    page.get_by_role('button', name='Sign In').click()

    pending_filter = page.get_by_test_id('category-filter-pending')
    pending_filter.click()
    assert 'bg-amber-500' in (pending_filter.get_attribute('class') or '')

    page.reload(wait_until='domcontentloaded')

    reloaded_pending_filter = page.get_by_test_id('category-filter-pending')
    assert 'bg-amber-500' in (reloaded_pending_filter.get_attribute('class') or '')
    visible_rows = page.locator('[data-testid^="item-row-"]')
    labels = visible_rows.evaluate_all("nodes => nodes.slice(0, 3).map(node => node.querySelector('button[aria-label^=\"Mark \"]')?.getAttribute('aria-label') || '')")

    assert labels
    assert all(label == 'Mark done' for label in labels)


def test_category_filter_persists_after_refresh(browser_page, live_server, seeded_category_filter_row_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_category_filter_row_data['email'])
    page.locator('#password').fill(seeded_category_filter_row_data['password'])
    page.get_by_role('button', name='Sign In').click()

    produce_filter = page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['produce']}")
    produce_filter.click()
    assert 'theme-filter-active' in (produce_filter.get_attribute('class') or '')

    page.reload(wait_until='domcontentloaded')

    reloaded_produce_filter = page.get_by_test_id(f"category-filter-{seeded_category_filter_row_data['category_ids']['produce']}")
    assert 'theme-filter-active' in (reloaded_produce_filter.get_attribute('class') or '')

    visible_rows = page.locator('[data-testid^="item-row-"]')
    visible_names = visible_rows.evaluate_all("nodes => nodes.map(node => node.querySelector('p.font-medium')?.textContent?.trim() || '')")

    assert visible_names == ['Apples']


def test_desktop_checkbox_toggle_stays_visible_in_place(browser_page, live_server, seeded_alphabetical_item_order_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.set_viewport_size({'width': 1280, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_alphabetical_item_order_data['email'])
    page.locator('#password').fill(seeded_alphabetical_item_order_data['password'])
    page.get_by_role('button', name='Sign In').click()

    first_row = page.locator('[data-testid^="item-row-"]').first
    first_row.wait_for()
    expect(first_row.locator('p.font-medium')).to_have_text('bananas')

    checkbox = first_row.get_by_role('button', name='Mark done')
    checkbox.click()

    expect(page.locator('[data-testid^="item-row-"]').first.locator('p.font-medium')).to_have_text('bananas')
    expect(page.locator('[data-testid^="item-row-"]').first.get_by_role('button', name='Mark pending')).to_be_visible()
    expect(page.get_by_test_id('item-detail-panel')).to_have_count(0)


def test_desktop_checkbox_left_edge_click_toggles_item(browser_page, live_server, seeded_alphabetical_item_order_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.set_viewport_size({'width': 1280, 'height': 900})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_alphabetical_item_order_data['email'])
    page.locator('#password').fill(seeded_alphabetical_item_order_data['password'])
    page.get_by_role('button', name='Sign In').click()

    first_row = page.locator('[data-testid^="item-row-"]').first
    first_row.wait_for()
    checkbox = first_row.get_by_role('button', name='Mark done')
    box = checkbox.bounding_box()

    assert box is not None

    page.mouse.click(box['x'] + 2, box['y'] + (box['height'] / 2))

    expect(first_row.get_by_role('button', name='Mark pending')).to_be_visible()
    expect(page.get_by_test_id('item-detail-panel')).to_have_count(0)


def test_settings_import_default_items_links_same_name_item_without_overwrite(browser_page, live_server, seeded_settings_import_default_items_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_settings_import_default_items_data['email'])
    page.locator('#password').fill(seeded_settings_import_default_items_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_settings_import_default_items_data['item_id']}")
    apples_row.wait_for()

    open_settings(page)
    page.get_by_test_id('settings-import-default-items').click()
    # Item is counted as "overwritten" (linked to template), even though user data is preserved
    expect(page.get_by_test_id('settings-import-default-items-message')).to_contain_text('Default items imported: 1 overwritten.')
    page.get_by_role('button', name='Close settings').nth(1).click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_settings_import_default_items_data['item_id']}")
    apples_row.click()
    open_detail_panel(page)

    # User's original data is preserved — import only linked the item to the template
    expect(page.get_by_test_id('detail-quantity-input')).to_have_value('9')
    expect(page.get_by_test_id('detail-unit-input')).to_have_value('crate')


def test_detail_sheet_stays_open_after_multiple_edits(browser_page, live_server, seeded_store_persistence_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()

    detail_sheet = page.get_by_test_id('item-detail-panel')
    expect(detail_sheet).to_be_visible()

    name_input = page.get_by_test_id('detail-name-input')
    name_input.fill('Apples Gala')
    name_input.blur()

    unit_input = page.get_by_test_id('detail-unit-input')
    unit_input.fill('bag')
    unit_input.blur()

    expect(detail_sheet).to_be_visible()
    expect(name_input).to_have_value('Apples Gala')
    expect(unit_input).to_have_value('bag')


def test_detail_sheet_name_edit_allows_spaces_mid_edit(browser_page, live_server, seeded_store_persistence_data, app):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_id = seeded_store_persistence_data['item_ids']['apples']
    apples_row = page.get_by_test_id(f'item-row-{apples_id}')
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)

    name_input = page.get_by_test_id('detail-name-input')
    name_input.click()
    name_input.press('End')
    name_input.press('Space')
    name_input.press_sequentially('Gala')
    name_input.blur()

    expect(name_input).to_have_value('Apples Gala')

    page.reload(wait_until='domcontentloaded')
    apples_row = page.get_by_test_id(f'item-row-{apples_id}')
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)
    expect(page.get_by_test_id('detail-name-input')).to_have_value('Apples Gala')

    with app.app_context():
        apples = db.session.get(Item, apples_id)
        assert apples.name == 'Apples Gala'


def test_detail_sheet_allows_manual_quantity_updates(browser_page, live_server, seeded_store_persistence_data, app):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)

    quantity_input = page.get_by_test_id('detail-quantity-input')
    quantity_input.click()
    quantity_input.press('Meta+A')
    quantity_input.press('Backspace')
    quantity_input.press_sequentially('7')
    quantity_input.blur()

    expect(quantity_input).to_have_value('7')

    page.reload(wait_until='domcontentloaded')
    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)
    expect(page.get_by_test_id('detail-quantity-input')).to_have_value('7')

    with app.app_context():
        apples = db.session.get(Item, seeded_store_persistence_data['item_ids']['apples'])
        assert apples.quantity == 7


def test_detail_sheet_allows_manual_price_updates(browser_page, live_server, seeded_store_persistence_data, app):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)

    price_input = page.get_by_test_id('detail-price-input')
    price_input.click()
    price_input.press('Meta+A')
    price_input.press('Backspace')
    price_input.press_sequentially('4.75')
    price_input.blur()

    expect(price_input).to_have_value('4.75')

    page.reload(wait_until='domcontentloaded')
    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()
    open_detail_panel(page)
    expect(page.get_by_test_id('detail-price-input')).to_have_value('4.75')

    with app.app_context():
        apples = db.session.get(Item, seeded_store_persistence_data['item_ids']['apples'])
        assert float(apples.price) == 4.75


def test_desktop_row_selection_opens_detail_panel(browser_page, live_server, seeded_store_persistence_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.click()

    detail_panel = page.get_by_test_id('item-detail-panel')
    expect(detail_panel).to_be_visible()
    expect(page.get_by_test_id('detail-name-input')).to_have_value('Apples')

    page.get_by_test_id('panel-close').click()
    expect(detail_panel).to_have_count(0)


def test_mobile_row_selection_shows_collapsed_detail_trigger(browser_page, live_server, seeded_store_persistence_data):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_store_persistence_data['email'])
    page.locator('#password').fill(seeded_store_persistence_data['password'])
    page.get_by_role('button', name='Sign In').click()

    apples_row = page.get_by_test_id(f"item-row-{seeded_store_persistence_data['item_ids']['apples']}")
    apples_row.wait_for()
    apples_row.dispatch_event('touchend')

    detail_trigger = page.get_by_test_id('open-detail-panel')
    expect(detail_trigger).to_be_visible()
    expect(detail_trigger).to_contain_text('Apples')


@pytest.fixture
def seeded_empty_list_user(app, create_user):
    user = create_user('empty-list-user@example.com')
    # No items or stores seeded — simulates a brand-new account.
    return {'email': user['email'], 'password': user['password']}


def test_empty_list_shows_onboarding_guidance_banner(browser_page, live_server, seeded_empty_list_user):
    sync_api = pytest.importorskip('playwright.sync_api')
    expect = sync_api.expect
    page = browser_page

    page.goto(f'{live_server}/login', wait_until='domcontentloaded')
    page.locator('#email').fill(seeded_empty_list_user['email'])
    page.locator('#password').fill(seeded_empty_list_user['password'])
    page.get_by_role('button', name='Sign In').click()

    # Wait for Alpine.js to fetch items and reveal the empty-state banner.
    empty_banner = page.get_by_text('Your list is empty')
    empty_banner.wait_for()

    # Verify both onboarding traces are visible.
    expect(page.get_by_text('Import the default list', exact=False)).to_be_visible()
    expect(page.get_by_text('Import Default Items', exact=False)).to_be_visible()
    expect(page.get_by_text('Default Grocery Items', exact=False)).to_be_visible()
    expect(page.get_by_text('Help & User Guide', exact=False)).to_be_visible()