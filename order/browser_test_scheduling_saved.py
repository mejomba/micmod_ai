"""Explicit, optional Chromium regression; no Django or live database required.

Run: python -m unittest order.browser_test_scheduling_saved -v
Requires playwright and Chromium (SCHEDULING_TEST_CHROMIUM may point to a
system executable). Fetch is mocked; backend contracts have Django tests.
"""
import os
import re
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, 'Install playwright for explicit browser regression')
class SavedViewBrowserTests(unittest.TestCase):
    endpoint = 'http://127.0.0.1:8000/order/scheduling-center/saved-views/'
    page_url = 'http://127.0.0.1:8000/order/scheduling-center/'

    @classmethod
    def setUpClass(cls):
        folder = Path(__file__).parent / 'templates/order/scheduling'
        script = (folder / 'center_live.html').read_text(encoding='utf-8')
        template = (folder / 'saved_views.html').read_text(encoding='utf-8')
        assert "{% url 'order:scheduling.saved_views' %}" in template
        start = script.index('  function savedMessage(')
        end = script.index("  document.addEventListener('submit'", start)
        cls.script = script[start:end]
        # Use the actual named submit buttons; the rest is a minimal fixture.
        buttons = re.findall(r'<button[^>]*name="action" value="([^"]+)"', template)
        assert buttons == ['create', 'replace', 'rename', 'delete']
        cls.html = '<div data-sc-root><form method="post" action="/order/scheduling-center/saved-views/" data-sc-saved-form>' + (
            '<input name="name" value="Test view"><input name="view_id" value="7">'
            '<input name="csrfmiddlewaretoken" value="fixture-token">'
            + ''.join('<button type="submit" name="action" value="%s">%s</button>' % (a, a) for a in buttons)
            + '<div data-sc-saved-message hidden></div></form></div>')
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        executable = os.environ.get('SCHEDULING_TEST_CHROMIUM')
        cls.browser = cls.playwright.chromium.launch(**({'executable_path': executable} if executable else {}))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.set_content('<base href="'+self.page_url+'">'+self.html)
        self.page.add_script_tag(content='''
            (()=>{
            const location={origin:'http://127.0.0.1:8000',href:document.baseURI};
            const root = () => document.querySelector('[data-sc-root]');
            const fa = () => false;
            let savingView=false, dirty=false, pending=false, generation=0;
            async function load(){generation++;}
            window.posts=[];
            window.reply={status:200,type:'application/json',body:'{"ok":true}'};
            const fetch=async (url,options)=>{
              window.posts.push({url:String(url),method:options.method,fields:Array.from(options.body.entries()),accept:options.headers.Accept});
              const r=window.reply;
              const response=new Response(r.body,{status:r.status,headers:{'Content-Type':r.type}});
              if(r.redirected)Object.defineProperty(response,'redirected',{value:true});
              return response;
            };
        ''' + self.script + '''
            document.querySelector('[data-sc-saved-form]').addEventListener('submit',saveView);
            })();
        ''')
        self.page.on('dialog', lambda dialog: dialog.accept())

    def reply(self,status,type,body,redirected=False):
        self.page.evaluate('(r) => {window.reply=r}',dict(status=status,type=type,body=body,redirected=redirected))

    def submit(self, action, expected, error=False):
        self.page.locator('[data-sc-saved-message]').evaluate('(n) => {n.hidden=true;n.textContent="";}')
        self.page.locator('button[value="%s"]' % action).click()
        self.page.wait_for_function('''expected => {
            const n=document.querySelector('[data-sc-saved-message]');
            return !n.hidden && n.textContent===expected && !document.querySelector('button:disabled');
        }''', arg=expected, timeout=3000)
        self.assertEqual(self.page.locator('[data-sc-saved-message]').evaluate('(n) => n.classList.contains("text-danger")'),error)
        post = self.page.evaluate('window.posts.at(-1)')
        self.assertEqual(post['url'],self.endpoint)
        self.assertEqual(post['method'],'POST')
        self.assertEqual(post['accept'],'application/json')
        self.assertEqual([v for k,v in post['fields'] if k=='action'],[action])
        self.assertIn(['csrfmiddlewaretoken','fixture-token'],post['fields'])

    def test_all_actions_use_literal_endpoint_despite_named_controls(self):
        self.assertEqual(self.page.locator('form').evaluate('(form) => String(form.action)'), '[object RadioNodeList]')
        for action in ('create','replace','rename','delete'):
            with self.subTest(action=action):
                self.submit(action,'Saved views updated.')
        self.assertEqual(self.page.evaluate("window.posts.length"),4)

    def test_http_html_and_invalid_json_are_handled(self):
        for status,content_type,body in ((404,'text/html','<!DOCTYPE html>private HTML'),
                (403,'text/html','<!DOCTYPE html>CSRF'),(200,'application/json','not-json')):
            with self.subTest(status=status):
                self.reply(status,content_type,body)
                self.submit('create','Operation failed: Invalid server response (HTTP %s)' % status,True)

    def test_json_error_preserved_and_login_redirect_handled(self):
        self.reply(409,'application/json','{"error":"Name already exists"}')
        self.submit('create','Operation failed: Name already exists',True)
        self.reply(200,'text/html','<!DOCTYPE html>Login',redirected=True)
        self.submit('create','Operation failed: Request redirected; check your session.',True)
