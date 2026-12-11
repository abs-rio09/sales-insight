"""Chromium offline prototype smoke tests; no production E2E or accessibility audit."""
from pathlib import Path
import json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[1]; HTML=(R/'prototype/index.html').read_text(encoding='utf-8'); checks=[]
def go(page,route):
    page.evaluate('(r)=>{location.hash=r}',route)
    page.wait_for_timeout(60)
def check(name,cond):
    assert cond,name
    checks.append(name)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    for width,height in [(1440,1000),(768,1000),(360,800)]:
        page=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1);errors=[];requests=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url));page.set_content(HTML)
        check(f'{width}: dashboard rendered',page.get_by_role('heading',name='Business overview').is_visible())
        for route in ['home','login','signup','forgot','reset','onboarding','privacy','terms','overview','sales','uploads','reviews','insights','settings']:
            go(page,route);page.wait_for_timeout(30)
            check(f'{width}: {route} no page overflow',page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'))
        go(page,'overview');page.locator('#range').select_option('all');check(f'{width}: all-time revenue',page.get_by_text('৳5,26,180',exact=True).is_visible());page.locator('#range').select_option('7');check(f'{width}: date range updates',page.get_by_text('2026-11-24 to 2026-11-30',exact=False).is_visible());page.locator('#range').select_option('30');page.get_by_role('button',name='Preview empty dashboard').click();check(f'{width}: empty state',page.get_by_role('heading',name='No sales yet').is_visible());page.get_by_role('button',name='Restore demo preview').click()
        if width==360:
            page.get_by_role('button',name='Menu').click();check('360: mobile menu opens',page.get_by_role('link',name='Import sales',exact=True).first.is_visible());page.keyboard.press('Escape');check('360: Escape closes menu and returns focus',page.get_by_role('button',name='Menu').get_attribute('aria-expanded')=='false' and page.get_by_role('button',name='Menu').evaluate('(e)=>e===document.activeElement'));page.get_by_role('button',name='Menu').click();page.locator('nav').get_by_role('link',name='Import sales').click()
        else:page.locator('nav').get_by_role('link',name='Import sales').click()
        page.get_by_role('button',name='Preview validation error').click();check(f'{width}: invalid import error',page.get_by_text('Sample rejection:',exact=False).is_visible());page.get_by_role('button',name='Try valid sample').click();page.get_by_role('button',name='Confirm simulated import').click();check(f'{width}: simulated confirm',page.get_by_text('Simulated import completed.',exact=False).is_visible())
        go(page,'reviews');page.get_by_role('button',name='Load sample reviews').click();check(f'{width}: sample reviews state',page.get_by_text('Showing 12 examples',exact=False).is_visible());go(page,'insights');page.get_by_role('button',name='Preview analysis states').click();page.get_by_role('button',name='Preview provider failure').click();check(f'{width}: simulated AI failure',page.get_by_text('Provider unavailable (simulated).',exact=False).is_visible());page.get_by_role('button',name='Preview retry').click();page.get_by_role('button',name='Preview completed state').click();check(f'{width}: simulated AI completed',page.get_by_text('Simulated completion;',exact=False).is_visible())
        go(page,'overview');page.locator('#range').select_option('30');page.evaluate('document.activeElement.blur()');page.screenshot(path=str(R/'prototype'/f'dashboard-{width}.png'),full_page=True)
        if width==1440:
            go(page,'home');page.screenshot(path=str(R/'prototype'/'landing-1440.png'),full_page=True)
        check(f'{width}: no JS errors or external requests',not errors and not any(urlparse(u).hostname not in ('127.0.0.1',None) for u in requests));page.close()
    browser.close()
(R/'docs/prototype-validation.json').write_text(json.dumps({'checks_passed':len(checks),'checks':checks,'scope':'Chromium local smoke tests, not production or full accessibility tests'},indent=2)+'\n');print('PASS',len(checks))
